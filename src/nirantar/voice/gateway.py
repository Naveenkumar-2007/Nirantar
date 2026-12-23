"""Voice gateway: Exotel Voicebot bidirectional stream (WebSocket) ↔ turn engine.

Inbound events (Exotel protocol): connected, start{stream_sid, call_sid, custom_parameters}, media{payload b64 PCM16
8 kHz}, dtmf, stop. Outbound: media{payload} chunks (3,200..100,000 bytes, multiple of 320), mark, clear.
Barge-in: if the caller SPEAKS (not line silence) while we are still sending audio, we send `clear` to stop playback.
Call-level effects (send link, opt-out, human transfer) are delegated to `on_action`, which the worker
wires to MCP tools — the gateway itself never touches payments or the database. Scripts come from `scripts_for`
(the worker resolves the tenant's approved scripts from the template registry); without it, platform defaults.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from nirantar.voice.audio import EndOfUtterance, exotel_chunks, rms
from nirantar.voice.providers import SpeechProvider, VoiceUnavailable
from nirantar.voice.turn import _OUTCOMES, CallSession, Understand

OnAction = Callable[[dict[str, Any], str], None]
ScriptsFor = Callable[[dict[str, Any], str], dict[str, str]]     # (custom_parameters, language) → scripts
ContextFor = Callable[[str], dict[str, Any]]                      # signed call token → server-side call context
OnFinish = Callable[[dict[str, Any], "CallRecord", str | None], bool | None]
DECISIVE = tuple(_OUTCOMES)                                       # what the call is remembered for
BARGE_IN_MS = 200     # caller SPEECH this long over our audio stops playback; a phone line streams silence all along
MAX_AUDIO_BYTES = 8000 * 2 * 300


@dataclass
class CallRecord:
    call_sid: str
    language: str
    turns: list[dict[str, Any]] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    barge_ins: int = 0


def build_app(speech_factory: Callable[[], SpeechProvider], on_action: OnAction,
              records: dict[str, CallRecord] | None = None, scripts_for: ScriptsFor | None = None,
              context_for: ContextFor | None = None, on_finish: OnFinish | None = None,
              app: FastAPI | None = None, understand: Understand | None = None) -> FastAPI:
    """With `context_for` (production), the call's content comes ONLY from the signed token in the stream (query
    parameter `token`, or the custom parameter `token` / `CustomField`); anything else the stream claims is ignored.
    Without it (unit tests), the stream's custom parameters are used."""
    app = app or FastAPI(title="nirantar-voice-gateway")

    @app.websocket("/voice/exotel")
    async def exotel_stream(ws: WebSocket) -> None:
        await ws.accept()
        session: CallSession | None = None
        vad = EndOfUtterance(8000)
        stream_sid, record = "", None
        speaking_until = 0.0
        loud_ms = 0.0
        ctx: dict[str, Any] = {}
        decisive: str | None = None
        recognizing = False
        finished = False
        remaining_audio = MAX_AUDIO_BYTES
        deadline = time.monotonic() + 300

        async def finish() -> bool:
            nonlocal finished
            if finished or record is None or on_finish is None or not ctx:
                return False
            finished = True
            outcome = decisive
            if not outcome and (recognizing or vad.pending_speech):
                outcome = "contact_review"
            return await asyncio.to_thread(on_finish, ctx, record, outcome) is not False

        async def send_audio(pcm: bytes) -> None:
            nonlocal speaking_until, loud_ms
            loud_ms = 0.0
            for chunk in exotel_chunks(pcm):
                await ws.send_text(json.dumps({"event": "media", "stream_sid": stream_sid,
                                               "media": {"payload": base64.b64encode(chunk).decode()}}))
            speaking_until = time.monotonic() + len(pcm) / 16000.0
            await ws.send_text(json.dumps({"event": "mark", "stream_sid": stream_sid, "mark": {"name": "reply_end"}}))

        try:
            while True:
                try:
                    timeout = min(30 if session else 10, deadline - time.monotonic())
                    raw = await asyncio.wait_for(ws.receive_text(), timeout=timeout)
                    if len(raw) > 150_000:
                        raise ValueError("oversize frame")
                    msg = json.loads(raw)
                    if not isinstance(msg, dict):
                        raise ValueError("invalid frame")
                except (TimeoutError, ValueError):
                    await ws.close(code=1008)
                    return
                event = msg.get("event")
                if event == "start":
                    if record is not None:
                        await ws.close(code=1008)
                        return
                    start = msg.get("start")
                    if not isinstance(start, dict) or not isinstance(start.get("custom_parameters") or {}, dict):
                        await ws.close(code=1008)
                        return
                    stream_sid = start.get("stream_sid", "")
                    params = start.get("custom_parameters", {}) or {}
                    if context_for is not None:
                        token = ws.query_params.get("token") or params.get("token") or params.get("CustomField") or ""
                        try:
                            ctx = await asyncio.to_thread(context_for, str(token))
                        except ValueError:
                            await ws.close(code=1008)             # policy violation: not a call we placed
                            return
                        if ctx.get("provider") == "exotel" and (
                                not ctx.get("expected_call_sid") or ctx["expected_call_sid"] != start.get("call_sid")):
                            await ws.close(code=1008)
                            return
                        params = {"language": ctx["language"], "merchant": ctx["merchant"],
                                  "amount_text": ctx["amount_text"], **{k: v for k, v in ctx.items()
                                                                         if k in ("tenant_id", "call_id", "plan",
                                                                                  "due_text")}}
                    lang = params.get("language", "en")
                    session = CallSession(language=lang, merchant=params.get("merchant", "your merchant"),
                                          amount_text=params.get("amount_text", ""), speech=speech_factory(),
                                          scripts=await asyncio.to_thread(scripts_for, params, lang)
                                          if scripts_for else None,
                                          plan=params.get("plan", ""), due_text=params.get("due_text", ""),
                                          understand=understand, tenant_id=str(params.get("tenant_id", "")),
                                          strict_contact=context_for is not None)
                    record = CallRecord(start.get("call_sid", ""), session.language)
                    if records is not None:
                        records[record.call_sid] = record
                    text, pcm, _ = await asyncio.to_thread(session.greeting)
                    record.turns.append({"role": "agent", "text": text})
                    await send_audio(pcm)
                elif event == "media" and session is not None and record is not None:
                    try:
                        pcm = base64.b64decode(msg["media"]["payload"], validate=True)
                        remaining_audio -= len(pcm)
                        if remaining_audio < 0 or len(pcm) > 100_000 or len(pcm) % 2:
                            raise ValueError("invalid PCM size")
                    except (binascii.Error, KeyError, TypeError, ValueError):
                        await ws.close(code=1008)
                        return
                    if time.monotonic() < speaking_until and rms(pcm) >= vad.threshold:
                        loud_ms += len(pcm) / 16.0             # 8 kHz PCM16: 16 bytes per millisecond
                        if loud_ms >= BARGE_IN_MS:
                            record.barge_ins += 1              # the caller talked over us: stop playback
                            speaking_until, loud_ms = 0.0, 0.0
                            await ws.send_text(json.dumps({"event": "clear", "stream_sid": stream_sid}))
                    utterance = vad.feed(pcm)
                    if vad.incomplete or (utterance and vad.pending_speech):
                        decisive = "contact_review"
                        await finish()
                        await ws.close()
                        return
                    if utterance:
                        recognizing = True
                        result = await asyncio.to_thread(session.turn, utterance)
                        recognizing = False
                        record.turns.append({"role": "caller", "text": result.transcript_redacted,
                                             "intent": result.intent, "understood_by": result.intent_source,
                                             "when": result.when, "stt_ms": result.stt_ms})
                        if result.reply_pcm:
                            record.turns.append({"role": "agent", "text": result.reply_text, "tts_ms": result.tts_ms})
                        if result.intent in DECISIVE:
                            decisive = result.intent
                        if result.action != "none":
                            record.actions.append(result.action)
                            if session.ended and on_finish and ctx and not await finish():
                                await ws.close()
                                return
                            await asyncio.to_thread(on_action, {"call_sid": record.call_sid,
                                                                "intent": result.intent, **ctx}, result.action)
                        if result.reply_pcm:
                            await send_audio(result.reply_pcm)
                        if session.ended:
                            await finish()
                            await ws.send_text(json.dumps({"event": "stop", "stream_sid": stream_sid}))
                            await ws.close()
                            return
                elif event == "stop":
                    await finish()
                    await ws.close()
                    return
        except WebSocketDisconnect:
            return
        except (VoiceUnavailable, httpx.HTTPError):
            if recognizing or vad.pending_speech:
                decisive = "contact_review"
            await finish()
            await ws.close(code=1011)
        finally:
            await finish()

    return app
