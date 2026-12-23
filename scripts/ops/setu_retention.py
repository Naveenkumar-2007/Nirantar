"""Check or purge expired FIU bindings, including suspended tenants. No network calls to the FIU."""
from __future__ import annotations

import argparse
import json
import os

from sqlalchemy import Engine, create_engine, text

from nirantar.db.session import tenant_tx
from nirantar.payments.setu_store import purge_expired


def cleanup(engine: Engine, tenant: str, *, apply: bool = False) -> int:
    with tenant_tx(tenant, engine) as c:
        if not c.scalar(text("SELECT 1 FROM core.tenants WHERE tenant_id=:t"), {"t": tenant}):
            raise ValueError("unknown tenant")
        if apply:
            return purge_expired(c, tenant, c.execute(text("SELECT clock_timestamp()")).scalar_one())
        return int(c.execute(text("SELECT count(*) FROM billing.setu_bindings "
                                  "WHERE tenant_id=:t AND expires_at<=now()"), {"t": tenant}).scalar_one())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--apply", action="store_true", help="delete expired bindings and audit the count")
    args = parser.parse_args()
    if not os.environ.get("DATABASE_URL"):
        parser.error("explicit DATABASE_URL required")
    engine = create_engine(os.environ["DATABASE_URL"], hide_parameters=True)
    try:
        count = cleanup(engine, args.tenant, apply=args.apply)
        print(json.dumps({"deleted" if args.apply else "expired": count}))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
