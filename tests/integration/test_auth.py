from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, event, text

from nirantar.core.clock import FixedClock
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.security.keys import (
    AuthError,
    authenticate_api_key,
    create_principal,
    issue_api_key,
    revoke_api_key,
)
from nirantar.security.rbac import Permission

pytestmark = pytest.mark.integration


def _tenant(engine: Engine) -> str:
    t = new_id("ten")
    with tenant_tx(t, engine) as c:
        c.execute(text("INSERT INTO core.tenants (tenant_id, name) VALUES (:t, 'x')"), {"t": t})
    return t


def test_api_key_roundtrip_permissions_and_revocation(app_engine: Engine) -> None:
    t = _tenant(app_engine)
    pid = create_principal(app_engine, t, "fin", "user", ["finance_approver"])
    key = issue_api_key(app_engine, t, pid)
    principal = authenticate_api_key(app_engine, key.plaintext)
    assert principal.tenant_id == t
    assert principal.can(Permission.APPROVALS_DECIDE)
    assert not principal.can(Permission.POLICY_ADMIN)

    revoke_api_key(app_engine, t, key.key_id)
    with pytest.raises(AuthError):
        authenticate_api_key(app_engine, key.plaintext)


def test_busy_key_checks_revocation_without_repeated_usage_writes(app_engine: Engine) -> None:
    t = _tenant(app_engine)
    key = issue_api_key(app_engine, t, create_principal(app_engine, t, "read", "user", ["viewer"]))
    clock = FixedClock(datetime.now(UTC))
    updates = []

    def observe(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE core.api_keys SET last_used_at"):
            updates.append(clock.now())

    event.listen(app_engine, "before_cursor_execute", observe)
    try:
        authenticate_api_key(app_engine, key.plaintext, clock)
        clock.advance(timedelta(seconds=60))
        authenticate_api_key(app_engine, key.plaintext, clock)
        assert len(updates) == 1
        clock.advance(timedelta(seconds=1))
        authenticate_api_key(app_engine, key.plaintext, clock)
        assert len(updates) == 2
        revoke_api_key(app_engine, t, key.key_id, clock)
        with pytest.raises(AuthError):
            authenticate_api_key(app_engine, key.plaintext, clock)
        assert len(updates) == 2
    finally:
        event.remove(app_engine, "before_cursor_execute", observe)


def test_tampered_or_cross_tenant_keys_fail(app_engine: Engine) -> None:
    a, b = _tenant(app_engine), _tenant(app_engine)
    key = issue_api_key(app_engine, a, create_principal(app_engine, a, "svc", "service", ["service_worker"]))
    _, rest = key.plaintext.split(".", 1)
    with pytest.raises(AuthError):  # same key id + secret presented under another tenant
        authenticate_api_key(app_engine, f"nk_{b}.{rest}")
    with pytest.raises(AuthError):
        authenticate_api_key(app_engine, key.plaintext[:-2] + "xx")
    with pytest.raises(AuthError):
        authenticate_api_key(app_engine, "garbage")


def test_expired_key_fails(app_engine: Engine) -> None:
    t = _tenant(app_engine)
    pid = create_principal(app_engine, t, "v", "user", ["viewer"])
    key = issue_api_key(app_engine, t, pid, expires_at=datetime.now(UTC) - timedelta(seconds=1))
    with pytest.raises(AuthError):
        authenticate_api_key(app_engine, key.plaintext)


def test_unknown_role_rejected(app_engine: Engine) -> None:
    t = _tenant(app_engine)
    with pytest.raises(ValueError):
        create_principal(app_engine, t, "x", "user", ["god_mode"])


def test_team_key_revocation_through_api(app_engine: Engine) -> None:
    from fastapi.testclient import TestClient

    from nirantar.api.app import create_app
    from nirantar.api.deps import Services

    tenant = _tenant(app_engine)
    owner = issue_api_key(app_engine, tenant, create_principal(app_engine, tenant, "owner", "user", ["owner"]))
    viewer = issue_api_key(app_engine, tenant, create_principal(app_engine, tenant, "viewer", "user", ["viewer"]))
    with TestClient(create_app(Services(engine=app_engine))) as client:
        path = "/v1/team/api-keys"
        admin = {"Authorization": f"Bearer {owner.plaintext}"}
        member = {"Authorization": f"Bearer {viewer.plaintext}"}
        assert client.get(path, headers=member).status_code == 403
        keys = client.get(path, headers=admin)
        assert keys.status_code == 200
        assert {row["key_id"] for row in keys.json()["items"]} == {owner.key_id, viewer.key_id}
        assert "key_hash" not in keys.text
        assert client.delete(f"{path}/{viewer.key_id}", headers=admin).status_code == 200
        assert client.get(path, headers=member).status_code == 401


def test_team_key_rotation_preserves_permissions_and_revokes_original(app_engine: Engine) -> None:
    from fastapi.testclient import TestClient

    from nirantar.api.app import create_app
    from nirantar.api.deps import Services

    tenant = _tenant(app_engine)
    owner_id = create_principal(app_engine, tenant, "owner", "user", ["owner"])
    viewer_id = create_principal(app_engine, tenant, "viewer", "user", ["viewer"])
    owner = issue_api_key(app_engine, tenant, owner_id)
    viewer = issue_api_key(app_engine, tenant, viewer_id)
    headers = {"Authorization": f"Bearer {owner.plaintext}"}
    path = f"/v1/team/api-keys/{viewer.key_id}/rotate"
    with TestClient(create_app(Services(engine=app_engine))) as client:
        response = client.post(path, headers=headers)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        replacement = authenticate_api_key(app_engine, response.json()["api_key"])
        assert replacement.principal_id == viewer_id
        assert replacement.roles == ("viewer",)
        with pytest.raises(AuthError):
            authenticate_api_key(app_engine, viewer.plaintext)
        assert client.post(path, headers=headers).status_code == 404
