"""Bounded Sarvam realtime recognition for one gateway-delimited PCM utterance."""
from __future__ import annotations

import base64
import json
import time
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlencode

from nirantar.voice.providers import SarvamSpeech, Transcript, VoiceUnavailable
from nirantar.voice.turn import contact_intent


def read_turn(events: Iterable[dict[str, Any]]) -> tuple[str, bool]:
    """An interim stop cannot be undone by a later hypothesis. Never persist interim text."""
    uncertain = False
    for event in events:
        name = event.get("event")
        if name in ("session.begin", "pong", "vad.speech_start", "vad.speech_end"):
            continue
        value = event.get("text")
        if name not in ("transcript.partial", "transcript.final") or not isinstance(value, str):
            break
        intent = contact_intent(value)
        if name == "transcript.partial":
            if intent == "opt_out":
                return value, False
            uncertain |= intent == "contact_review"
            continue
        return value, not value.strip() or (uncertain and intent != "opt_out")
    return "", True


class RealtimeSpeech(SarvamSpeech):
    def stt(self, pcm: bytes, rate: int, language: str) -> Transcript:
        from websockets.exceptions import WebSocketException
        from websockets.sync.client import connect

        if rate not in (8000, 16000) or len(pcm) % 2 or len(pcm) > rate * 60 or not any(pcm):
            return Transcript("", None, 0, review=True)
        start = time.monotonic()
        params = urlencode(dict(model="saaras:v4", language_code="auto", encoding="linear16", sample_rate=rate,
                                endpointing="manual", mode="codemix", stream_type="balanced"))
        try:
            with connect("wss://api.sarvam.ai/speech-to-text-realtime/ws?" + params, additional_headers=self._h,
                         open_timeout=6, close_timeout=1, max_size=65536) as ws:
                def events() -> Iterable[dict[str, Any]]:
                    for _ in range(128):
                        remaining = start + 15 - time.monotonic()
                        if remaining <= 0:
                            return
                        event = json.loads(ws.recv(timeout=remaining))
                        if not isinstance(event, dict):
                            return
                        yield event

                ws.send(json.dumps({"event": "speech_start"}))
                for i in range(0, len(pcm), rate // 5):
                    chunk = pcm[i:i + rate // 5]
                    ws.send(json.dumps({"event": "audio_input", "audio": base64.b64encode(chunk).decode()}))
                ws.send(json.dumps({"event": "speech_end"}))
                text, review = read_turn(events())
                return Transcript(text, None, int((time.monotonic() - start) * 1000), review=review)
        except (OSError, ValueError, WebSocketException):
            raise VoiceUnavailable("realtime recognition unavailable") from None
