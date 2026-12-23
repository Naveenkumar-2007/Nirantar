"""Backup → restore drill: proves a backup can actually be restored and is complete.

    uv run python scripts/ops/restore_drill.py [--container nirantar-postgres-1] [--db nirantar]

1. pg_dump the live database (custom format, the same as deploy/backup.sh) inside the Postgres container;
2. restore it into a throwaway database with a unique random name;
3. verify: same migration version, same row counts in every table, every business's ledger balanced, RLS still on,
   the app role still cannot read across businesses;
4. drop the throwaway database. Prints a report; exit code 1 if anything differs.
Nothing is printed from the data itself — only counts and checks.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import uuid

from sqlalchemy import Connection, create_engine, text

OWNER = "postgresql+psycopg://nirantar_owner:nirantar_owner@localhost:25432/{db}"
APP = "postgresql+psycopg://nirantar_app:nirantar_app@localhost:25432/{db}"


def run_in_db(container: str, *args: str) -> bytes:
    return subprocess.run(["docker", "exec", container, *args], check=True, capture_output=True).stdout  # noqa: S603,S607


# Platform routing tables without RLS BY DESIGN (ADR-0019): they hold a peppered hash of a phone number and the
# business id, to route an inbound WhatsApp message before any business is known. Identity lookup before
# tenant selection, platform incident records and shared templates also use application access checks.
PLATFORM_TABLES = {
    "comms.wa_routes", "comms.wa_message_ids", "core.users", "core.user_memberships", "core.invites",
    "core.oauth_clients", "core.oauth_requests", "core.payment_incidents",
    "config.whatsapp_templates", "config.sms_templates",
}


def counts_in(c: Connection) -> dict[str, int]:
    tables: list[str] = list(c.execute(text(
        "SELECT schemaname || '.' || tablename FROM pg_tables WHERE schemaname NOT IN "
        "('pg_catalog','information_schema') ORDER BY 1")).scalars())
    # table names come from pg_tables, never from input
    return {t: int(c.execute(text(f"SELECT count(*) FROM {t}")).scalar_one()) for t in tables}  # noqa: S608


def counts(db: str) -> dict[str, int]:
    e = create_engine(OWNER.format(db=db))
    with e.connect() as c:
        out = counts_in(c)
    e.dispose()
    return out


def checks(db: str) -> dict[str, object]:
    e = create_engine(OWNER.format(db=db))
    with e.connect() as c:
        version: str = c.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        unbalanced: int = c.execute(text(
            "SELECT count(*) FROM (SELECT tenant_id, entry_id FROM ledger.lines GROUP BY tenant_id, entry_id "
            "HAVING sum(CASE WHEN side='D' THEN amount_minor ELSE -amount_minor END) <> 0) x")).scalar_one()
        unprotected: list[str] = list(c.execute(text(
            "SELECT n.nspname || '.' || k.relname FROM pg_class k JOIN pg_namespace n ON n.oid=k.relnamespace WHERE "
            "k.relkind IN ('r','p') AND n.nspname IN ('billing','ledger','ops','comms','ai','events','ingest',"
            "'experiments','audit','config','core') AND NOT "
            "k.relrowsecurity")).scalars())
        no_rls = [t for t in unprotected if t not in PLATFORM_TABLES]
        missing_indexes = []
        if version >= "0043":
            for index in ("billing.payments_debit_evidence_idx", "experiments.exposures_latest_contact_idx"):
                if not c.scalar(text("SELECT indisvalid AND indisready FROM pg_index "
                                     "WHERE indexrelid=to_regclass(:idx)"), {"idx": index}):
                    missing_indexes.append(index)
        mismatches = c.scalar(text("SELECT count(*) FROM ingest.provider_events "
                                   "WHERE encode(sha256(body),'hex')<>body_sha256"))
        if version >= "0042":
            mismatches += c.scalar(text(
                "SELECT count(*) FROM ingest.webhook_conflicts x JOIN ingest.provider_events e "
                "USING (tenant_id,raw_event_id) WHERE x.original_sha256<>e.body_sha256"))
    e.dispose()
    app = create_engine(APP.format(db=db))
    with app.connect() as c:                       # no tenant set → RLS must hide every business's rows
        readable = list(c.scalars(text(
            "SELECT format('%I.%I',schemaname,tablename) FROM pg_tables WHERE rowsecurity "
            "AND has_table_privilege(current_user,format('%I.%I',schemaname,tablename),'SELECT')"
        )))
        leaked = sum(int(c.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())  # noqa: S608
                     for table in readable)
        bindings = c.scalar(text("SELECT to_regclass('billing.setu_bindings') IS NOT NULL"))
        if bindings:
            if not c.scalar(text("SELECT relforcerowsecurity FROM pg_class "
                                 "WHERE oid='billing.setu_bindings'::regclass")):
                no_rls.append("billing.setu_bindings (not forced)")
        elif version >= "0041":
            no_rls.append("billing.setu_bindings (missing)")
        if version >= "0042":
            if not c.scalar(text("SELECT relforcerowsecurity FROM pg_class "
                                 "WHERE oid='ingest.webhook_conflicts'::regclass")):
                no_rls.append("ingest.webhook_conflicts (not forced)")
            if c.scalar(text("SELECT has_table_privilege(current_user,'ingest.webhook_conflicts',"
                             "'UPDATE, DELETE, TRUNCATE')")):
                no_rls.append("ingest.webhook_conflicts (mutable by application)")
    app.dispose()
    return {"migration": version, "unbalanced_ledger_entries": int(unbalanced),
            "missing_or_invalid_indexes": missing_indexes, "rls_tables_probed": len(readable),
            "webhook_digest_mismatches": int(mismatches),
            "tenant_tables_without_rls": no_rls, "rows_visible_without_tenant": int(leaked)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--container", default="nirantar-postgres-1")
    ap.add_argument("--db", default="nirantar")
    a = ap.parse_args()
    if not re.fullmatch("[a-z][a-z0-9_]{0,62}", a.db) or not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]*", a.container):
        ap.error("invalid local database or container name")
    drill = f"nirantar_drill_{uuid.uuid4().hex}"
    dump = ""
    t0 = time.monotonic()
    snap_engine = create_engine(OWNER.format(db=a.db), isolation_level="REPEATABLE READ")
    run_in_db(a.container, "createdb", "-U", "nirantar_owner", drill)
    try:
        dump = run_in_db(a.container, "mktemp").decode().strip()
        with snap_engine.connect() as snap:
            snapshot: str = snap.execute(text("SELECT pg_export_snapshot()")).scalar_one()
            live = counts_in(snap)
            run_in_db(a.container, "pg_dump", "-U", "nirantar_owner", "-Fc", f"--snapshot={snapshot}",
                      "-f", dump, a.db)
        dumped = time.monotonic() - t0
        run_in_db(a.container, "pg_restore", "-U", "nirantar_owner", "--exit-on-error", "--no-owner",
                  "--role=nirantar_owner", "-d", drill, dump)
        run_in_db(a.container, "psql", "-U", "nirantar_owner", "-d", drill, "-v", "ON_ERROR_STOP=1",
                  "-c", f"GRANT CONNECT ON DATABASE {drill} TO nirantar_app")
        restored = time.monotonic() - t0 - dumped
        back = counts(drill)
        diff = {t: (live.get(t), back.get(t)) for t in set(live) | set(back) if live.get(t) != back.get(t)}
        live_c, back_c = checks(a.db), checks(drill)
    finally:
        snap_engine.dispose()
        try:
            run_in_db(a.container, "dropdb", "-U", "nirantar_owner", drill)
        finally:
            if dump:
                run_in_db(a.container, "rm", "-f", "--", dump)
    ok = (not diff and live_c["migration"] == back_c["migration"] and back_c["unbalanced_ledger_entries"] == 0
          and back_c["webhook_digest_mismatches"] == 0
          and not back_c["missing_or_invalid_indexes"] and back_c["rls_tables_probed"]
          and back_c["rls_tables_probed"] == live_c["rls_tables_probed"]
          and not back_c["tenant_tables_without_rls"] and back_c["rows_visible_without_tenant"] == 0)
    report = {"ok": ok, "tables": len(live), "rows": sum(live.values()), "tables_differing": diff,
              "restored_checks": back_c, "dump_seconds": round(dumped, 1), "restore_seconds": round(restored, 1)}
    print(json.dumps(report, indent=2, default=str))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
