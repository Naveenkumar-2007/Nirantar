"""Private local review. One dedicated database, no fixtures, payment adapters or workers."""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from nirantar.db.session import DEFAULT_APP_URL


def permitted(method: str, path: str) -> bool:
    if method == "POST":
        return path == "/v1/businesses"
    return method == "GET" and (
        path in {"/health", "/ready", "/version"} or (path.startswith("/v1/") and not path.startswith("/v1/platform"))
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    # No external API keys or production configuration may enter this process.
    keys = ["DATA_KEYS", "API_KEY_PEPPER", "APPROVAL_SIGNING_KEY", "PLATFORM_ADMIN_KEY"]
    keep = {
        *keys,
        "PATH",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "PROGRAMFILES",
        "COMSPEC",
        "PATHEXT",
        "WINDIR",
        "SYSTEMDRIVE",
    }
    for key in list(os.environ):
        if key.upper() not in keep:
            del os.environ[key]
    if not all(os.environ.get(k) for k in keys):
        raise SystemExit("Use scripts/workspace.ps1 to unlock local keys.")
    database = "nirantar_workspace_review"
    owner = "postgresql+psycopg://nirantar_owner:nirantar_owner@127.0.0.1:25432/"
    with create_engine(owner + "postgres", isolation_level="AUTOCOMMIT").connect() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname=:name"), {"name": database}):
            conn.exec_driver_sql("CREATE DATABASE nirantar_workspace_review")
    with create_engine(owner + database).begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    os.environ.update(
        NIRANTAR_ENV="local",
        NIRANTAR_NO_DOTENV="1",
        NIRANTAR_DEMO="0",
        NIRANTAR_OIDC_ISSUER="http://localhost:18180/realms/nirantar",
        NIRANTAR_OIDC_AUDIENCE="nirantar-api",
        REDIS_URL="redis://127.0.0.1:6379/12",
        DATABASE_URL=DEFAULT_APP_URL.rsplit("/", 1)[0] + "/" + database,
        DATABASE_OWNER_URL=owner + database,
        RELAY_DATABASE_URL=owner + database,
        NIRANTAR_TASK_QUEUE=database,
        NIRANTAR_PUBLIC_APP_URL="http://localhost:3010",
    )
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    import uvicorn
    from fastapi import Request
    from fastapi.responses import JSONResponse

    from nirantar.api.serve import app

    @app.middleware("http")
    async def review_only(request: Request, call_next):
        if request.headers.get("host") != "127.0.0.1:18087" or not permitted(request.method, request.url.path):
            return JSONResponse({"detail": "This action is disabled in local review."}, status_code=403)
        return await call_next(request)

    uvicorn.run(app, host="127.0.0.1", port=18087, access_log=False, proxy_headers=False, ws="none")


if __name__ == "__main__":
    main()
