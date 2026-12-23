"""Controlled sandbox API contract. No live FIU or merchant data."""
import base64
import json
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from nirantar.api.app import create_app
from nirantar.api.deps import Services
from nirantar.billing.service import create_tenant
from nirantar.core.canonical import sha256_hex
from nirantar.core.crypto import _keyring
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.security.keys import create_principal, issue_api_key

pytestmark = pytest.mark.integration
ROOT = "/v1/banking/setu"


@pytest.fixture
def sandbox(monkeypatch):
    _keyring.cache_clear()
    env = dict(SETU_CLIENT_ID="test-client", SETU_CLIENT_SECRET="test-secret",
               SETU_PRODUCT_INSTANCE_ID="test-product", SETU_TENANT_ID=new_id("ten"), SETU_SANDBOX_VUA="0000000000",
               SETU_BASE_URL="https://fiu-sandbox.setu.co/v2/", NIRANTAR_SETU_SANDBOX="1",
               SETU_RELAY_TOKEN=secrets.token_hex(32), NIRANTAR_ENV="test", NIRANTAR_DEMO="0",
               API_KEY_PEPPER=secrets.token_hex(32), DATA_KEYS="test:" + base64.b64encode(secrets.token_bytes(32)).decode())
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    yield env
    _keyring.cache_clear()


@pytest.mark.parametrize("end_state", ["relay", "revoke", "timeout"])
def test_sandbox_lifecycle(app_engine, sandbox, monkeypatch, end_state):
    t, other = sandbox["SETU_TENANT_ID"], new_id("ten")
    for tenant in (t, other):
        with tenant_tx(tenant, app_engine) as c:
            create_tenant(c, tenant, "Bank test", {"synthetic": True})

    def auth(tenant, role="finance_approver", kind="user"):
        actor = create_principal(app_engine, tenant, "Test", kind, [role])
        return {"Authorization": "Bearer " + issue_api_key(app_engine, tenant, actor).plaintext}

    cid, sid, snap = str(uuid4()), str(uuid4()), new_id("recon")
    now = datetime.now(UTC)
    dates = {"from": (now - timedelta(hours=1)).isoformat(), "to": now.isoformat()}
    account = {"fipId": "test-bank", "fiType": "DEPOSIT", "linkRefNumber": "private-account"}
    state = {"status": "PENDING"}
    bank_state = {"status": "PENDING", "amount": "1.50"}
    calls = []

    def provider(req):
        assert req.url.host == "fiu-sandbox.setu.co"
        assert req.headers["x-client-id"] == sandbox["SETU_CLIENT_ID"]
        assert req.headers["x-client-secret"] == sandbox["SETU_CLIENT_SECRET"]
        assert req.headers["x-product-instance-id"] == sandbox["SETU_PRODUCT_INSTANCE_ID"]
        calls.append(req.url.path)
        if req.url.path == "/v2/consents":
            assert json.loads(req.content)["vua"] == sandbox["SETU_SANDBOX_VUA"]
            return httpx.Response(201, json={"id": cid, "status": "PENDING",
                "url": f"https://fiu-sandbox.setu.co/v2/consents/webview/{cid}"})
        if req.url.path.endswith("/revoke"):
            if end_state == "timeout":
                raise httpx.ReadTimeout("private-account")
            return httpx.Response(200, json={"status": "REVOKED"})
        if req.url.path == f"/v2/consents/{cid}":
            return httpx.Response(200, json={"id": cid, **state, "detail": {
                "accounts": [account], "fiTypes": ["DEPOSIT"], "dataRange": dates,
                "consentStart": dates["from"], "consentExpiry": (now + timedelta(hours=1)).isoformat()}})
        if req.url.path == "/v2/sessions":
            return httpx.Response(201, json={**json.loads(req.content), "id": sid, "status": "PENDING"})
        assert req.url.path == f"/v2/sessions/{sid}"
        bank = {"type": "deposit", "summary": {"currency": "INR"}, "linkedAccRef": "private-account",
                "profile": {"name": "private-profile"},
                "transactions": {"transaction": [{"txnId": "tx", "type": "CREDIT", "amount": bank_state["amount"],
                                                  "transactionTimestamp": dates["to"]}]}}
        return httpx.Response(200, json={"id": sid, "consentId": cid, "status": bank_state["status"], "format": "json",
            "dataRange": dates, "fips": [{"fipID": "test-bank", "accounts": [{"status": "DELIVERED",
                "linkRefNumber": "private-account", "data": {"account": bank}}]}]})

    svc = Services(engine=app_engine, extra={"setu_transport": httpx.MockTransport(provider)})
    client = TestClient(create_app(svc))
    user = auth(t)
    headers = {**user, "Idempotency-Key": str(uuid4())}
    body = {"start": dates["from"], "end": dates["to"], "days": 1}
    create = ROOT + "/consents"
    for bad in (auth(other), auth(t, "viewer"), auth(t, kind="service")):
        assert client.post(create, headers={**headers, **bad}, json=body).status_code == 403
    for name, value in (("NIRANTAR_SETU_SANDBOX", "0"), ("NIRANTAR_DEMO", "1"), ("NIRANTAR_ENV", "production"),
                        ("SETU_BASE_URL", "https://fiu.setu.co/v2/"), ("DATA_KEYS", ""), ("SETU_CLIENT_ID", "")):
        with monkeypatch.context() as patch:
            patch.setenv(name, value)
            assert client.post(create, headers=headers, json=body).status_code == 503
    invalid = client.post(create, headers=headers, json={**body, "vua": "private-account"})
    assert invalid.status_code == 422 and "private-account" not in invalid.text
    assert not calls
    created = client.post(create, headers=headers, json=body)
    assert created.status_code == 201 and created.headers["cache-control"] == "no-store"
    assert client.post(create, headers=headers, json=body).status_code == 409
    assert len(calls) == 1
    scope = {"consent_id": cid}
    revocation = create + "/revocation-status"
    assert client.post(revocation, headers=user, json=scope).status_code == 409
    assert len(calls) == 1
    status = create + "/status"
    assert client.post(status, headers=user, json=scope).json() == {"status": "PENDING"}
    state["status"] = "ACTIVE"
    active = client.post(status, headers=user, json=scope)
    assert active.status_code == 200 and "private-account" not in active.text
    selected = {**scope, "account_selector": active.json()["account_selector"]}
    account["linkRefNumber"] = "other-account"
    assert client.post(ROOT + "/sessions", headers=headers, json=selected).status_code == 409
    assert "/v2/sessions" not in calls
    account["linkRefNumber"] = "private-account"
    session = client.post(ROOT + "/sessions", headers=headers, json=selected)
    assert session.status_code == 201 and session.json()["session_id"] == sid
    report = {"items": [{"entity_id": "p", "type": "payment", "settled": True, "match": "matched",
                        "settlement_id": "s", "settlement_utr": "utr", "credit": 150, "debit": 0, "currency": "INR"}]}
    with tenant_tx(t, app_engine) as c:
        c.execute(text("INSERT INTO billing.settlement_snapshots (tenant_id,snapshot_id,provider,year,month,"
                       "content_hash,report) VALUES (:t,:s,'test',2026,12,:h,CAST(:r AS jsonb))"),
                  {"t": t, "s": snap, "h": sha256_hex(report), "r": json.dumps(report)})
    compare = ROOT + "/reconcile"
    preview = ROOT + "/sessions/credits"
    assert client.post(preview, headers=user, json={"session_id": sid}).json() == {"status": "PENDING"}
    bank_state["status"] = "COMPLETED"
    statement = client.post(preview, headers=user, json={"session_id": sid})
    assert statement.status_code == 200 and statement.headers["cache-control"] == "no-store"
    assert "private-profile" not in statement.text and "private-account" not in statement.text
    assert statement.json()["credits"] == [{"entry_id": "tx", "currency": "INR", "amount_minor": 150,
                                           "at": dates["to"]}]
    mapping = {"session_id": sid, "snapshot_id": snap, "utr_by_transaction": {"tx": "utr"},
               "statement_hash": statement.json()["statement_hash"]}
    bank_state["amount"] = "1.51"
    assert client.post(compare, headers=user, json=mapping).status_code == 409
    with tenant_tx(t, app_engine) as c:
        assert not c.scalar(text("SELECT count(*) FROM billing.bank_comparisons"))
    bank_state["amount"] = "1.50"
    result = client.post(compare, headers=user, json=mapping)
    assert result.status_code == 200 and result.json()["all_matched"] is True
    assert result.json()["bank_statement_verified"] is False and "utr_by_transaction" not in result.text
    assert client.post(compare, headers=user, json=mapping).json() == result.json()
    if end_state == "relay":
        event = {"type": "CONSENT_STATUS_UPDATE", "consentId": cid, "success": True, "data": {"status": "REVOKED"}}
        path = "/internal/setu/consent"
        assert client.post(path, headers=user, json=event).status_code == 401
        for _ in range(2):
            relay = {"Authorization": "Bearer " + sandbox["SETU_RELAY_TOKEN"]}
            assert client.post(path, headers=relay, json=event).status_code == 204
    else:
        res = client.post(create + "/revoke", headers=headers, json=scope)
        assert res.status_code == (409 if end_state == "timeout" else 200)
        assert "private-account" not in res.text
        if end_state == "timeout":
            assert res.json()["detail"] == {"code": "fiu_submission_unconfirmed", "retry_allowed": False}
            assert client.post(revocation, headers=user, json=scope).json() == {
                "local_blocked": True, "provider_status": "ACTIVE", "revocation_confirmed": False}
        state["status"] = "REVOKED"
        with monkeypatch.context() as patch:
            patch.setenv("SETU_PRODUCT_INSTANCE_ID", "other-product")
            assert client.post(revocation, headers=user, json=scope).status_code == 409
        assert client.post(revocation, headers=user, json=scope).json() == {
            "local_blocked": True, "provider_status": "REVOKED", "revocation_confirmed": True}
        assert calls.count(f"/v2/consents/{cid}/revoke") == 1
    count = len(calls)
    assert client.post(compare, headers=user, json=mapping).status_code == 409
    assert client.post(preview, headers=user, json={"session_id": sid}).status_code == 409
    assert len(calls) == count
    with tenant_tx(t, app_engine) as c:
        assert c.scalar(text("SELECT count(*) FROM billing.setu_bindings")) == 0
        assert c.scalar(text("SELECT count(*) FROM billing.bank_comparisons")) == 1
