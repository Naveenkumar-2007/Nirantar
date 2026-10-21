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
    else:
        for tid, name in list_businesses():
            print(tid, name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
