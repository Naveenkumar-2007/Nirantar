"""B3: one real business on Razorpay TEST mode, end to end through the running API.

    uv run python scripts/scenarios/razorpay_live.py setup          # business, Razorpay test keys, plan, customer,
                                                                    # enrolment, a real payment link (prints its URL)
    uv run python scripts/scenarios/razorpay_live.py check          # after you pay: provider poll → verified → ledger

Needs the local stack (API on :18080 with NIRANTAR_COMMS=mock so no real WhatsApp is sent; services running).
Secrets come from .env and are never printed; the business's API keys live in .local/b3-business.json.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local" / "b3-business.json"
API = os.environ.get("NIRANTAR_API", "http://localhost:18080")


def _env() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _state() -> dict[str, Any]:
    return json.loads(STATE.read_text(encoding="utf-8"))


def _save(d: dict[str, Any]) -> None:
    STATE.write_text(json.dumps(d, indent=2), encoding="utf-8")


def _api(key: str) -> httpx.Client:
    return httpx.Client(base_url=API, headers={"Authorization": f"Bearer {key}"}, timeout=60)


def _ok(r: httpx.Response) -> Any:
    if r.status_code >= 400:
        raise SystemExit(f"{r.request.method} {r.request.url.path} → {r.status_code}: {r.text[:300]}")
    return r.json()


def setup() -> None:
    if not STATE.exists():
        from nirantar.admin import create_business
        from nirantar.core.dotenv import load_dotenv

        load_dotenv()
        create_business("Chai Club Bengaluru", "subscription", str(STATE),
                        ("owner", "finance_approver", "viewer", "checkout_ingest"))
    st = _state()
    owner = _api(st["api_keys"]["owner"])
    print(f"business {st['tenant_id']} ({st['name']})")
    env = _env()
    if "razorpay" not in st:
        r = _ok(owner.post("/v1/onboarding/razorpay", json={"key_id": env["RAZORPAY_KEY_ID"],
                                                             "key_secret": env["RAZORPAY_KEY_SECRET"]}))
        st["razorpay"] = {"mode": r["mode"], "webhook_url": r["webhook_url"]}     # the webhook secret is NOT kept
        _save(st)
    print(f"razorpay connected in {st['razorpay']['mode']} mode")
    if "plan_id" not in st:
        st["plan_id"] = _ok(owner.post("/v1/plans", json={"name": "Chai Club Monthly", "amount_rupees": 10,
                                                          "interval": "monthly"}))["plan_id"]
        _save(st)
    if "customer_id" not in st:
        st["customer_id"] = _ok(owner.post("/v1/customers", json={
            "name": "Asha Rao", "phone": "+919000000101", "language": "hi", "whatsapp_consent": True,
            "consent_source": "B3 scenario: signup form"}))["customer_id"]
        _save(st)
    if "debit_id" not in st:
        r = _ok(owner.post("/v1/subscriptions", json={"customer_id": st["customer_id"], "plan_id": st["plan_id"],
                                                      "start_on": datetime.now(UTC).date().isoformat()}))
        st["subscription_id"], st["debit_id"] = r["subscription_id"], r["debits_created"][0]
        _save(st)
    r = _ok(owner.post(f"/v1/debits/{st['debit_id']}/payment-request", params={"send": "false"}))
    st["pay_url"] = r["url"]
    _save(st)
    print(f"plan {st['plan_id']} · customer {st['customer_id']} · debit {st['debit_id']} (₹10)")
    print(f"message sent: {r['sent']} (mock channel)")
    print(f"PAY HERE (Razorpay test mode): {r['url']}")


def check(wait_s: int = 600) -> None:
    st = _state()
    owner = _api(st["api_keys"]["owner"])
    deadline = time.time() + wait_s
    while True:
        poll = _ok(owner.post("/v1/payments/check"))
        debit = _ok(owner.get(f"/v1/debits/{st['debit_id']}"))
        status = debit["debit"]["status"]
        print(f"poll: scanned {poll['scanned']}, changed {poll['changed']} · debit {status}")
        if status == "succeeded" or time.time() > deadline:
            break
        time.sleep(15)
    print(json.dumps({"debit": debit["debit"], "timeline": debit.get("timeline", [])[-6:]}, indent=2, default=str))


if __name__ == "__main__":
    {"setup": setup, "check": check}[sys.argv[1] if len(sys.argv) > 1 else "setup"]()
