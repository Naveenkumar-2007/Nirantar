"""Local, isolated FastAPI demo with the repository's existing Docker services and E2E identity."""

import base64
import os
import secrets
import subprocess
import sys
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text

from nirantar.core.demo import assert_safe
from nirantar.db.session import DEFAULT_APP_URL
from nirantar.security.oidc import OIDCVerifier, add_membership, touch_user


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    config = dict(
        line.split("=", 1)
        for line in (root / ".env").read_text().splitlines()
        if line.startswith("NIRANTAR_") and "=" in line
    )
    issuer = "http://localhost:18180/realms/nirantar"
    if config["NIRANTAR_OIDC_ISSUER"] != issuer:
        raise SystemExit("Only the local test realm is permitted")
    os.environ.update(
        NIRANTAR_ENV="local",
        NIRANTAR_NO_DOTENV="1",
        NIRANTAR_DEMO="1",
        NIRANTAR_OIDC_ISSUER=issuer,
        NIRANTAR_OIDC_AUDIENCE="nirantar-api",
        REDIS_URL="redis://127.0.0.1:6379/14",
    )
    assert_safe()
    token = httpx.post(
        issuer + "/protocol/openid-connect/token",
        data={
            "client_id": "nirantar-e2e",
            "client_secret": config["NIRANTAR_E2E_CLIENT_SECRET"],
            "grant_type": "password",
            "username": config["NIRANTAR_E2E_USER"],
            "password": config["NIRANTAR_E2E_USER_PASSWORD"],
        },
        follow_redirects=False,
        trust_env=False,
    )
    token.raise_for_status()
    claims = OIDCVerifier.from_env().verify(token.json()["access_token"])
    name = "nirantar_focus_" + secrets.token_hex(4)
    os.environ.update(NIRANTAR_TASK_QUEUE=name, TEMPORAL_ADDRESS="127.0.0.1:7233", TEMPORAL_NAMESPACE="default")
    owner = "postgresql+psycopg://nirantar_owner:nirantar_owner@localhost:25432/"
    with create_engine(owner + "postgres", isolation_level="AUTOCOMMIT").connect() as c:
        c.exec_driver_sql("CREATE DATABASE " + name)
    with create_engine(owner + name).begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    os.environ.update(
        DATABASE_URL=DEFAULT_APP_URL.rsplit("/", 1)[0] + "/" + name,
        DATABASE_OWNER_URL=owner + name,
        RELAY_DATABASE_URL=owner + name,
        DATA_KEYS="focus:" + base64.b64encode(secrets.token_bytes(32)).decode(),
        API_KEY_PEPPER=secrets.token_hex(32),
        APPROVAL_SIGNING_KEY=secrets.token_hex(32),
        PLATFORM_ADMIN_KEY=secrets.token_hex(32),
    )
    print("Dedicated database", name, flush=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    if sys.argv[1:] == ["--empty-review"]:
        # Explicit local integration test. New database, no seed, no provider keys or worker.
        import uvicorn

        os.environ.update(NIRANTAR_DEMO="0", REDIS_URL="redis://127.0.0.1:6379/13")
        from nirantar.api.serve import app

        uvicorn.run(app, host="127.0.0.1", port=18087, access_log=False)
        return
    from nirantar.db.session import get_engine
    from nirantar.demo.seed import seed

    engine = get_engine()
    from nirantar.demo.receivable import partial_invoice

    demo = seed(engine, 36)
    partial_invoice(engine, demo["tenant_id"])
    touch_user(engine, claims)
    add_membership(engine, claims["sub"], demo["tenant_id"], ["owner"], None)
    print("Synthetic business ready", flush=True)
    import asyncio

    asyncio.run(serve(name))


async def serve(queue: str) -> None:
    import uvicorn
    from temporalio.client import Client

    from nirantar.api.serve import app
    from nirantar.services.worker import WorkerDeps, build_worker

    services = app.state.services
    client = await Client.connect("127.0.0.1:7233")
    services.extra.update(temporal=client, task_queue=queue)
    worker = build_worker(client, WorkerDeps(services.engine, services.provider, services.comms), task_queue=queue)
    async with worker:
        print("Dedicated Temporal worker ready", flush=True)
        await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=18086, access_log=False)).serve()


if __name__ == "__main__":
    main()
