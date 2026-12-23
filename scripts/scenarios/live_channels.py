"""B5: one real WhatsApp message and one real Exotel call — ONLY to WHATSAPP_TEST_RECIPIENT, only 09:00-20:00 IST.

    uv run python scripts/scenarios/live_channels.py templates     # read-only: the account's approved templates
    uv run python scripts/scenarios/live_channels.py whatsapp NAME LANG [PARAM...]   # sends ONE template message
    uv run python scripts/scenarios/live_channels.py call          # places ONE call (Exotel → the configured flow)
    uv run python scripts/scenarios/live_channels.py call-status   # read-only: what Exotel says happened

Each send needs the owner's explicit approval. Secrets come from .env and are never printed; the recipient is shown
masked. A send is recorded in .local/b5-live.json and is never repeated (delete the entry to send again).
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local" / "b5-live.json"
IST = ZoneInfo("Asia/Kolkata")


def _env() -> None:
    from nirantar.core.dotenv import load_dotenv

    load_dotenv()


def _recipient() -> str:
    import os

    to = os.environ.get("WHATSAPP_TEST_RECIPIENT", "").strip().replace(" ", "")
    if not to:
        raise SystemExit("WHATSAPP_TEST_RECIPIENT is not set")
    return to


def _mask(n: str) -> str:
    return f"{n[:3]}******{n[-4:]}"


def _state() -> dict[str, Any]:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def _save(d: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(d, indent=2), encoding="utf-8")


def _daytime() -> None:
    now = datetime.now(IST)
    if not 9 <= now.hour < 20:
        raise SystemExit(f"refused: {now:%H:%M} IST is outside the 09:00-20:00 contact window")


def templates() -> None:
    from nirantar.channels.whatsapp import WhatsAppCloud

    wa = WhatsAppCloud.from_env()
    if wa is None:
        raise SystemExit("WhatsApp is not configured")
    for t in wa.list_templates():
        print(f"{t['status']:<10} {t['category']:<14} {t['language']:<6} {t['name']}")


def whatsapp(template: str, language: str, params: list[str]) -> None:
    from nirantar.channels.whatsapp import WhatsAppCloud, WhatsAppError

    _daytime()
    st = _state()
    if "whatsapp" in st:
        raise SystemExit(f"already sent: {st['whatsapp']}")
    wa = WhatsAppCloud.from_env()
    if wa is None:
        raise SystemExit("WhatsApp is not configured")
    to = _recipient()
    try:
        mid = wa.send_template(to, template, language, params)
        st["whatsapp"] = {"at": datetime.now(UTC).isoformat(), "to": _mask(to), "template": template,
                          "message_id": mid, "result": "accepted by Meta"}
    except WhatsAppError as e:
        st["whatsapp_error"] = {"at": datetime.now(UTC).isoformat(), "to": _mask(to), "code": e.code,
                                "error": str(e)[:200]}
        _save(st)
        raise SystemExit(f"WhatsApp refused: {str(e)[:200]}") from None
    _save(st)
    print(json.dumps(st["whatsapp"], indent=2))


def call() -> None:
    from nirantar.voice.exotel import ExotelClient, ExotelError

    _daytime()
    st = _state()
    if "call" in st:
        raise SystemExit(f"already placed: {st['call']}")
    ex = ExotelClient.from_env()
    if ex is None:
        raise SystemExit("Exotel is not configured")
    to = _recipient()
    try:
        placed = ex.place_call(to, "b5-live-check", None, time_limit_s=120)
    except ExotelError as e:
        st["call_error"] = {"at": datetime.now(UTC).isoformat(), "to": _mask(to), "status": e.status,
                            "error": str(e)[:200]}
        _save(st)
        raise SystemExit(f"Exotel refused: {str(e)[:200]}") from None
    st["call"] = {"at": datetime.now(UTC).isoformat(), "to": _mask(to), "call_sid": placed.call_sid,
                  "status": placed.status}
    _save(st)
    print(json.dumps(st["call"], indent=2))


def call_status() -> None:
    from nirantar.voice.exotel import ExotelClient

    st = _state()
    ex = ExotelClient.from_env()
    if ex is None or "call" not in st:
        raise SystemExit("no call to check")
    c = ex.get_call(st["call"]["call_sid"])
    keep = ("Status", "StartTime", "EndTime", "Duration", "Direction", "AnsweredBy")
    print(json.dumps({k: c.get(k) for k in keep}, indent=2))


if __name__ == "__main__":
    _env()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "templates"
    if cmd == "whatsapp":
        whatsapp(sys.argv[2] if len(sys.argv) > 2 else "hello_world", sys.argv[3] if len(sys.argv) > 3 else "en_US",
                 sys.argv[4:])
    else:
        {"templates": templates, "call": call, "call-status": call_status}[cmd]()
