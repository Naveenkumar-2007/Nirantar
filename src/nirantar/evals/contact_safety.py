"""Opt-in Sarvam evaluation using synthetic speech only. Never places a call."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from nirantar.voice.audio import EndOfUtterance
from nirantar.voice.providers import SarvamSpeech, SpeechProvider, StubSpeech
from nirantar.voice.turn import CallSession, contact_intent


def metrics(rows: list[dict[str, Any]], field: str) -> dict[str, Any]:
    tp = sum(bool(r[field] and r["stop"]) for r in rows)
    fp = sum(bool(r[field] and not r["stop"]) for r in rows)
    fn = sum(bool(not r[field] and r["stop"]) for r in rows)
    tn = len(rows) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "false_positive_rate": fp / (tn + fp) if tn + fp else None,
            "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
            "false_negative_rate": fn / (tp + fn) if tp + fn else None}


def run(speech: SarvamSpeech) -> dict[str, Any]:
    dataset = Path(__file__).resolve().parents[3] / "evals/voice/contact_safety.yaml"
    rng = np.random.default_rng(97)
    clips = []
    for lang, stop, condition, words in yaml.safe_load(dataset.read_text(encoding="utf-8")):
        pcm = speech.tts(words, lang, 8000)[0] if words else bytes(24000)
        if condition == "noisy":
            a = np.frombuffer(pcm, dtype="<i2").astype(float)
            noise = rng.normal(0, np.sqrt(np.mean(a * a)) / 5, a.size)
            pcm = np.clip(a + noise, -32768, 32767).astype("<i2").tobytes()
        elif condition == "interrupted":
            pcm = pcm[:len(pcm) // 4 * 2]
        clips.append((lang, stop, condition, pcm))
    return score_clips(speech, clips)


def score_clips(speech: SpeechProvider, clips: list[tuple[str, bool, str, bytes]]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for lang, stop, condition, pcm in clips:
        transcript = speech.stt(pcm, 8000, lang)
        text = transcript.text
        # The stream can end before VAD delivers a final turn. Measure this flag separately from recognition.
        vad = EndOfUtterance(8000)
        turn = vad.feed(pcm if condition == "interrupted" else pcm + bytes(11200))
        intent = "no_speech"
        if vad.pending_speech:
            intent = "contact_review"
        elif turn:
            if transcript.review and contact_intent(text) != "opt_out":
                intent = "contact_review"
            else:
                intent = CallSession(lang, "Test", "", StubSpeech([text]), strict_contact=True).turn(turn).intent
        rows.append({"case": len(rows) + 1, "language": lang, "condition": condition, "stop": stop,
                     "stt_ms": transcript.latency_ms, "pending_speech": vad.pending_speech,
                     "empty_transcript": not text.strip(), "provider_review": transcript.review,
                     "recognized": contact_intent(text) == "opt_out",
                     "decision": intent, "suppressed": intent in ("contact_review", "opt_out", "hardship",
                                                                  "dispute", "already_paid", "wrong_person")})
    return {"n": len(rows), "recognition": metrics(rows, "recognized"), "suppression": metrics(rows, "suppressed"),
            "missed_stops": [r["case"] for r in rows if r["stop"] and not r["suppressed"]],
            "held_controls": [r["case"] for r in rows if not r["stop"] and r["suppressed"]],
            "rows": rows}


if __name__ == "__main__":
    from nirantar.core.demo import is_demo
    from nirantar.core.dotenv import load_dotenv

    parser = argparse.ArgumentParser()
    parser.add_argument("--speech", action="store_true", required=True)
    parser.add_argument("--realtime", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    load_dotenv()
    if is_demo():
        parser.error("speech disabled in demo mode")
    from nirantar.voice.realtime import RealtimeSpeech

    result = run(RealtimeSpeech() if args.realtime else SarvamSpeech())
    result["transport"] = "realtime" if args.realtime else "rest"
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print({k: v for k, v in result.items() if k != "rows"})
