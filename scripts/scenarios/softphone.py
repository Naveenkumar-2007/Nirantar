"""Local voice test: talk to the recovery voice agent through the laptop's mic and speaker (no phone network).

    uv run python scripts/scenarios/softphone.py call [en|hi|te]   # a call about the B3 debit → opens the page link
    uv run python scripts/scenarios/softphone.py show              # the transcript and outcome of the last call

The call is real in every way except the phone network: it is recorded in comms.calls, its content comes only from
the signed call token, and a promise to pay sends the payment link through the gateway (mock channel locally).
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
B3 = ROOT / ".local" / "b3-business.json"
STATE = ROOT / ".local" / "softphone.json"
API = "http://localhost:18080"


def call(language: str) -> None:
    from nirantar.db.session import get_engine
    from nirantar.voice import calls

    b3 = json.loads(B3.read_text(encoding="utf-8"))
    engine = get_engine()
    call_id = calls.create(engine, b3["tenant_id"], b3["customer_id"], b3["debit_id"], language, datetime.now(UTC),
                           provider="browser")
    STATE.write_text(json.dumps({"tenant_id": b3["tenant_id"], "call_id": call_id}), encoding="utf-8")
    print(f"call {call_id} ({language}) for {b3['name']} — open this in Chrome or Edge, allow the microphone:")
    print(f"{API}/voice/softphone?token={calls.token_for(b3['tenant_id'], call_id)}")


def show() -> None:
    from nirantar.db.session import get_engine, tenant_tx
    from nirantar.voice import calls

    st = json.loads(STATE.read_text(encoding="utf-8"))
    engine = get_engine()
    with tenant_tx(st["tenant_id"], engine) as c:
        r = c.execute(text("SELECT status, outcome, language, created_at, ended_at FROM comms.calls "
                           "WHERE call_id=:c"), {"c": st["call_id"]}).mappings().one()
    print(json.dumps(dict(r), default=str, indent=2, ensure_ascii=False))
    for t in calls.transcript(engine, st["tenant_id"], st["call_id"]):
        print(f"{t.get('role', '?'):>6}: {t.get('text', '')}" + (f"   [{t['intent']}]" if t.get("intent") else ""))


if __name__ == "__main__":
    from nirantar.core.dotenv import load_dotenv

    load_dotenv()
    if len(sys.argv) > 1 and sys.argv[1] == "show":
        show()
    else:
        call(sys.argv[2] if len(sys.argv) > 2 else "en")
