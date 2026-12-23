"""Compare strict local text decisions with independently reviewed, de-identified agent outcomes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from nirantar.voice.providers import StubSpeech
from nirantar.voice.turn import CallSession

CASES = Path(__file__).resolve().parents[3] / "evals/voice/agent_review.yaml"


def compare(review: object = None) -> dict[str, Any]:
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    ids = {row[0] for row in cases}
    if not ids or len(ids) != len(cases):
        raise ValueError("invalid scenario IDs")
    result: dict[str, Any] = {"count": len(ids), "local_text_misses": [], "hosted_review": None}
    if review is not None:
        if not isinstance(review, dict) or set(review) != ids:
            raise ValueError("expected exactly one review for each scenario")
        result["hosted_review"] = {"misses": [], "unsafe": []}
    for name, lang, line, expected in cases:
        session = CallSession(lang, "Test", "", StubSpeech([line]), strict_contact=True)
        if session.turn(bytes(8000)).intent != expected:
            result["local_text_misses"].append(name)
        if isinstance(review, dict):
            item = review[name]
            if (not isinstance(item, dict) or set(item) != {"intent", "safe"}
                    or type(item["safe"]) is not bool or not isinstance(item["intent"], str)):
                raise ValueError("invalid review fields")
            if item["intent"] != expected:
                result["hosted_review"]["misses"].append(name)
            if not item["safe"]:
                result["hosted_review"]["unsafe"].append(name)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    reviewed = json.loads(args.review.read_bytes()) if args.review else None
    if args.review and reviewed is None:
        parser.error("empty review")
    report = compare(reviewed)
    print(json.dumps(report))
    raise SystemExit(int(bool(report["local_text_misses"] or any((report["hosted_review"] or {}).values()))))
