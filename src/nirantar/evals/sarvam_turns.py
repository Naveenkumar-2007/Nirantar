"""Opt-in synthetic voice loop. Three fixed test inputs, no phone, no customer or action tools."""
from __future__ import annotations

import argparse
import json
import os
from typing import Any

import httpx

from nirantar.llm.gateway import LLMGateway
from nirantar.voice.providers import SarvamSpeech, SpeechProvider, VoiceUnavailable
from nirantar.voice.turn import CallSession
from nirantar.voice.understand import understand

CASES = (
    ("en", "The transfer went through this morning.", "already_paid"),
    ("hi", "मुझे दोबारा फोन मत करना।", "opt_out"),
    ("te", "ఇది నా నంబర్ కాదు.", "wrong_person"),
)


def evaluate(speech: SpeechProvider, gateway: LLMGateway) -> dict[str, Any]:
    rows = []
    for language, line, expected in CASES:
        row: dict[str, Any] = {"language": language, "expected": expected, "passed": False}
        rows.append(row)
        before = len(gateway.records)
        try:
            row["stage"] = "input_synthesis"
            pcm, _ = speech.tts(line, language, 8000)
            row["stage"] = "turn"
            session = CallSession(language, "Test", "", speech, strict_contact=True,
                                  understand=lambda t, lang, rule, _: understand(t, lang, gateway, rule, tier="voice"))
            turn = session.turn(pcm)
            row.update(stage="complete", decision=turn.intent, source=turn.intent_source,
                       stt_ms=turn.stt_ms, tts_ms=turn.tts_ms, audio=bool(turn.reply_pcm),
                       passed=turn.intent == expected and session.ended and bool(turn.reply_pcm))
        except (VoiceUnavailable, httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            row["failure"] = type(exc).__name__
        row["model_calls"] = len(gateway.records) - before
    return {"source": "synthetic", "rows": rows,
            "passed": all(r["passed"] for r in rows) and any(r.get("source") == "llm" for r in rows)}


if __name__ == "__main__":
    from nirantar.core.demo import is_demo
    from nirantar.core.dotenv import load_dotenv

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-synthetic", required=True, action="store_true")
    parser.parse_args()
    load_dotenv()
    if is_demo() or os.getenv("NIRANTAR_ENV", "local") not in {"local", "test"}:
        parser.error("requires local or test environment outside demo mode")
    report = evaluate(SarvamSpeech(), LLMGateway.from_env())
    print(json.dumps(report, indent=2))
    raise SystemExit(int(not report["passed"]))
