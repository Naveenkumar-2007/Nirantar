"""Operator CLI for self-hosted Nirantar.

    uv run python -m nirantar.admin create-business --name "Kaveri Handlooms" --segment ecommerce \
        --out .local/kaveri.json
    uv run python -m nirantar.admin issue-key --tenant ten_... --role checkout_ingest --out .local/store-key.json
    uv run python -m nirantar.admin list-businesses

Creates a business and its first API keys without the web sign-in (the first business on a fresh install, scripted
setups, CI). Keys are written ONLY to the --out file (mode 600 where supported) and never printed; the business id is
printed. Everything else — providers, customers, plans — goes through the API with those keys, the same as the app.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text

from nirantar.core.dotenv import load_dotenv
from nirantar.core.ids import new_id

SEGMENTS = ("subscription", "ecommerce", "b2b", "lending", "sip", "insurance")
ROLES = ("owner", "ops_analyst", "finance_approver", "compliance_officer", "viewer", "checkout_ingest")


def _write_secret_file(path: str, data: dict[str, object]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:                          # Windows: ACLs, not modes
        pass


def create_business(name: str, segment: str, out: str, roles: tuple[str, ...]) -> str:
    from nirantar.billing.service import create_tenant
    from nirantar.db.session import get_engine, tenant_tx
    from nirantar.security.keys import create_principal, issue_api_key

    if segment not in SEGMENTS:
        raise SystemExit(f"segment must be one of {SEGMENTS}")
    engine = get_engine()
    tenant = new_id("ten")
    with tenant_tx(tenant, engine) as c:
        create_tenant(c, tenant, name, {"segments": [segment], "created_via": "admin-cli",
                                        "onboarding": {"status": "started"}})
    keys = {}
    for role in roles:
        pid = create_principal(engine, tenant, f"cli-{role}", "service" if role == "checkout_ingest" else "user",
                               [role])
        keys[role] = issue_api_key(engine, tenant, pid).plaintext
    _write_secret_file(out, {"tenant_id": tenant, "name": name, "segment": segment,
                             "created_at": datetime.now(UTC).isoformat(), "api_keys": keys})
    return tenant


def issue_key(tenant: str, role: str, out: str) -> None:
    from nirantar.db.session import get_engine
    from nirantar.security.keys import create_principal, issue_api_key

    if role not in ROLES:
        raise SystemExit(f"role must be one of {ROLES}")
    engine = get_engine()
    pid = create_principal(engine, tenant, f"cli-{role}", "service" if role == "checkout_ingest" else "user", [role])
    key = issue_api_key(engine, tenant, pid).plaintext
    _write_secret_file(out, {"tenant_id": tenant, "role": role, "api_key": key})


def list_businesses() -> list[tuple[str, str]]:
    from sqlalchemy import create_engine

    owner = create_engine(os.environ.get("DATABASE_OWNER_URL",
                                         "postgresql+psycopg://nirantar_owner:nirantar_owner@localhost:25432/nirantar"))
    with owner.connect() as c:
        rows = c.execute(text("SELECT tenant_id, name FROM core.tenants ORDER BY created_at DESC LIMIT 50")).all()
    return [(r.tenant_id, r.name) for r in rows]


def replay_events(tenant: str, types: tuple[str, ...], since_hours: int) -> dict[str, int]:
    """Feed a business's recorded events (the outbox) through the event bridge again — e.g. after the bridge was
    down. Safe to repeat: the bridge starts each workflow at most once and signals are idempotent."""
    import asyncio
    from collections import Counter
    from datetime import timedelta

    from temporalio.client import Client

    from nirantar.contracts.events import EventEnvelope
    from nirantar.db.session import get_engine, tenant_tx
    from nirantar.payments.providers.resolver import ProviderResolver
    from nirantar.services.bridge import EventBridge

    engine = get_engine()
    since = datetime.now(UTC) - timedelta(hours=since_hours)
    with tenant_tx(tenant, engine) as c:
        rows: list[Any] = list(c.execute(text(
            "SELECT envelope FROM events.outbox WHERE event_type = ANY(:t) AND created_at >= :s ORDER BY created_at"),
            {"t": list(types), "s": since}).scalars().all())
    envelopes = [EventEnvelope.model_validate(r if isinstance(r, dict) else json.loads(r)) for r in rows]

    async def run() -> dict[str, int]:
        client = await Client.connect(os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"))
        bridge = EventBridge(engine, client, ProviderResolver(engine))
        out: Counter[str] = Counter()
        for ev in envelopes:
            out[f"{ev.event_type}:{await bridge.handle(ev)}"] += 1
        return dict(out)

    return asyncio.run(run())


def check_llm() -> list[dict[str, str]]:
    """Every (provider, model) in the LLM routing, checked against the provider's live catalogue where it has one.
    A retired model silently breaks a fallback chain; this finds it before customers do. Keys are never printed."""
    import httpx
    import yaml

    default = Path(__file__).resolve().parent / "settings" / "defaults" / "llm_routing.yaml"
    routing = yaml.safe_load(Path(os.environ.get("NIRANTAR_LLM_ROUTING") or default).read_text(
        encoding="utf-8"))["routes"]
    groq: set[str] | None = None
    if os.environ.get("GROQ_API_KEY"):
        r = httpx.get("https://api.groq.com/openai/v1/models",
                      headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}, timeout=20)
        groq = {m["id"] for m in r.json().get("data", [])} if r.status_code == 200 else None
    out = []
    for tier, chain in routing.items():
        for provider, model in chain:
            if provider == "groq":
                status = "no key" if groq is None else ("ok" if model in groq else "NOT AVAILABLE")
            else:
                status = "configured" if os.environ.get(f"{provider.upper()}_API_KEY") else "no key"
            out.append({"tier": tier, "provider": provider, "model": model, "status": status})
    return out


def sms_templates() -> list[dict[str, str]]:
    """Every SMS template in the registry, as the exact text to register on the DLT portal (ADR-0036)."""
    from nirantar.channels.sms import to_dlt_text
    from nirantar.settings import templates

    out = []
    for key in sorted(k for k in templates.specs() if k.startswith("sms.")):
        for lang in ("en", "hi", "te"):
            body = templates.platform_default(key, lang)
            if body:
                out.append({"key": key, "language": lang, "register_this_text": to_dlt_text(body)})
    return out


def register_sms_template(key: str, language: str, dlt_template_id: str, sms_type: str) -> None:
    """Store the id the DLT portal issued. The registered text is derived from the registry, so it matches exactly."""
    from sqlalchemy import create_engine

    from nirantar.channels.sms import to_dlt_text
    from nirantar.settings import templates

    body = templates.platform_default(key, language)
    if body is None or not key.startswith("sms."):
        raise SystemExit(f"no SMS template {key} in {language}")
    if not dlt_template_id.isdigit():
        raise SystemExit("the DLT template id is the number the DLT portal issued")
    owner = create_engine(os.environ.get("DATABASE_OWNER_URL",
                                         "postgresql+psycopg://nirantar_owner:nirantar_owner@localhost:25432/nirantar"))
    with owner.begin() as c:
        c.execute(text("INSERT INTO config.sms_templates (template_key, language, dlt_template_id, registered_text, "
                       "sms_type) VALUES (:k, :l, :i, :t, :s) ON CONFLICT (template_key, language) DO UPDATE SET "
                       "dlt_template_id=EXCLUDED.dlt_template_id, registered_text=EXCLUDED.registered_text, "
                       "sms_type=EXCLUDED.sms_type, active=true"),
                  {"k": key, "l": language, "i": dlt_template_id, "t": to_dlt_text(body), "s": sms_type})


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    ap = argparse.ArgumentParser(prog="nirantar.admin")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cb = sub.add_parser("create-business")
    cb.add_argument("--name", required=True)
    cb.add_argument("--segment", default="subscription", choices=SEGMENTS)
    cb.add_argument("--out", required=True, help="file to write the API keys to (never printed)")
    cb.add_argument("--roles", default="owner,finance_approver,viewer,checkout_ingest")
    ik = sub.add_parser("issue-key")
    ik.add_argument("--tenant", required=True)
    ik.add_argument("--role", required=True, choices=ROLES)
    ik.add_argument("--out", required=True)
    sub.add_parser("list-businesses")
    sub.add_parser("check-llm")
    sub.add_parser("sms-templates")
    rs = sub.add_parser("register-sms-template")
    rs.add_argument("--key", required=True)
    rs.add_argument("--lang", required=True, choices=("en", "hi", "te"))
    rs.add_argument("--dlt-id", required=True)
    rs.add_argument("--type", default="service", choices=("transactional", "service", "promotional"))
    rp = sub.add_parser("replay-events")
    rp.add_argument("--tenant", required=True)
    rp.add_argument("--types", default="checkout.updated,invoice.issued,subscription.debit_scheduled")
    rp.add_argument("--since-hours", type=int, default=24)
    a = ap.parse_args(argv)
    if a.cmd == "create-business":
        roles = tuple(r.strip() for r in a.roles.split(",") if r.strip())
        bad = [r for r in roles if r not in ROLES]
        if bad:
            raise SystemExit(f"unknown roles {bad}")
        tenant = create_business(a.name, a.segment, a.out, roles)
        print(f"created business {tenant}; API keys written to {a.out}")
    elif a.cmd == "issue-key":
        issue_key(a.tenant, a.role, a.out)
        print(f"key for {a.role} written to {a.out}")
    elif a.cmd == "check-llm":
        rows = check_llm()
        for r in rows:
            print(f"{r['tier']:<7} {r['provider']:<7} {r['model']:<32} {r['status']}")
        return 1 if any(r["status"] == "NOT AVAILABLE" for r in rows) else 0
    elif a.cmd == "sms-templates":
        for r in sms_templates():
            print(f"{r['key']} [{r['language']}]")
            print(f"  {r['register_this_text']}")
    elif a.cmd == "register-sms-template":
        register_sms_template(a.key, a.lang, a.dlt_id, a.type)
        print(f"registered {a.key} [{a.lang}] → DLT {a.dlt_id}")
    elif a.cmd == "replay-events":
        types = tuple(t.strip() for t in a.types.split(",") if t.strip())
        print(json.dumps(replay_events(a.tenant, types, a.since_hours), indent=2))
    else:
        for tid, name in list_businesses():
            print(tid, name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
