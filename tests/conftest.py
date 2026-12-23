from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, text


def _load_dotenv() -> None:
    """Load repo-root .env without overriding real environment variables."""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists() or os.environ.get("NIRANTAR_NO_DOTENV") == "1":   # CI parity: no local secrets
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()
# Tests never talk to the real WhatsApp account (it would message real-looking numbers). Opt in explicitly for the
# live check: NIRANTAR_LIVE_WHATSAPP=1.
if os.environ.get("NIRANTAR_LIVE_WHATSAPP") != "1":
    for _k in [k for k in os.environ if k.startswith("WHATSAPP_")]:
        os.environ.pop(_k)
# …and never place a real phone call: the Exotel account is removed unless explicitly asked (NIRANTAR_LIVE_VOICE=1).
if os.environ.get("NIRANTAR_LIVE_VOICE") != "1":
    for _k in [k for k in os.environ if k.startswith("EXOTEL_")]:
        os.environ.pop(_k)

TEST_DB = "nirantar_soak_test" if os.environ.get("NIRANTAR_SOAK") == "1" else "nirantar_test"


def _use_test_database() -> None:
    """Locally, tests get their OWN database (created and migrated on first use), never the one the running stack
    serves: test businesses then cannot reach the live event bridge or a demo business. An explicit DATABASE_URL
    (CI) or NIRANTAR_TEST_SHARED_DB=1 keeps the old behaviour."""
    if os.environ.get("DATABASE_URL") or os.environ.get("NIRANTAR_TEST_SHARED_DB") == "1":
        return
    base = "postgresql+psycopg://nirantar_owner:nirantar_owner@localhost:25432"
    try:
        admin = create_engine(f"{base}/nirantar", isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 2})
        with admin.connect() as c:
            if c.execute(text("SELECT 1 FROM pg_database WHERE datname=:d"), {"d": TEST_DB}).first() is None:
                c.execute(text(f"CREATE DATABASE {TEST_DB} OWNER nirantar_owner"))
                c.execute(text(f"GRANT CONNECT ON DATABASE {TEST_DB} TO nirantar_app"))
        admin.dispose()
        owner = create_engine(f"{base}/{TEST_DB}", isolation_level="AUTOCOMMIT")
        with owner.connect() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        owner.dispose()
    except Exception:
        return                                   # Postgres not running: the fixtures skip (or fail in CI) as before
    os.environ["DATABASE_OWNER_URL"] = f"{base}/{TEST_DB}"
    os.environ["DATABASE_URL"] = f"postgresql+psycopg://nirantar_app:nirantar_app@localhost:25432/{TEST_DB}"
    if TEST_DB == "nirantar_soak_test":
        from nirantar.events.relay import DEFAULT_RELAY_URL

        os.environ["RELAY_DATABASE_URL"] = DEFAULT_RELAY_URL.rsplit("/", 1)[0] + "/" + TEST_DB
        os.environ["NIRANTAR_KAFKA_TOPIC_PREFIX"] = "nirantar_soak_test_v2"
    # Keep local test Iceberg catalog entries and objects away from the running merchant pipeline.
    if not os.environ.get("NIRANTAR_LAKE_CATALOG_URI") and not os.environ.get("NIRANTAR_LAKE_WAREHOUSE"):
        os.environ["NIRANTAR_LAKE_CATALOG_URI"] = f"{base}/{TEST_DB}"
        os.environ["NIRANTAR_LAKE_WAREHOUSE"] = "s3://nirantar-test/warehouse"
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(Path(__file__).resolve().parent.parent / "alembic.ini")), "head")


_use_test_database()
if os.environ.get("NIRANTAR_BACKEND_ACCEPTANCE") == "1" and not os.environ.get(
    "DATABASE_URL", ""
).endswith("/nirantar_test"):
    raise RuntimeError("Backend acceptance requires the isolated nirantar_test database")

APP_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://nirantar_app:nirantar_app@localhost:25432/nirantar"
)
OWNER_URL = os.environ.get(
    "DATABASE_OWNER_URL", "postgresql+psycopg://nirantar_owner:nirantar_owner@localhost:25432/nirantar"
)


def _reachable(url: str) -> bool:
    try:
        eng = create_engine(url, connect_args={"connect_timeout": 2})
        with eng.connect() as c:
            c.execute(text("select 1"))
        eng.dispose()
        return True
    except Exception:
        return False


def _unavailable(reason: str) -> None:
    """Skip locally; FAIL in CI (NIRANTAR_REQUIRE_SERVICES=1) so skipped tests can't hide breakage."""
    if os.environ.get("NIRANTAR_REQUIRE_SERVICES") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def app_engine() -> Iterator[Engine]:
    if not _reachable(APP_URL):
        _unavailable("Postgres not reachable; run `docker compose up -d` and `alembic upgrade head`")
    eng = create_engine(APP_URL)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Engine]:
    if not _reachable(OWNER_URL):
        _unavailable("Postgres not reachable")
    eng = create_engine(OWNER_URL)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def lake(app_engine: Engine) -> Iterator[object]:
    """Iceberg lakehouse on SeaweedFS (docker compose `objectstore`) with its catalog in Postgres."""
    try:
        from nirantar.data.lake import Lake

        lk = Lake.from_env()
        lk.catalog.list_namespaces()
    except ImportError:
        _unavailable("data extra not installed: uv sync --extra data")
    except Exception as exc:  # object store or catalog DB not running
        _unavailable(f"lakehouse not reachable: {type(exc).__name__}")
    yield lk
