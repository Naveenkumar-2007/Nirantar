import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.payments.setu_consent import SetuControl
from nirantar.payments.setu_store import purge_expired


@pytest.mark.integration
@pytest.mark.parametrize("failure", ["none", "timeout", "redirect", "expired", "revocation_timeout",
                                     "other_bank", "wrong_account", "missing_account", "multiple_accounts",
                                     "PAUSED", "REVOKED", "EXPIRED", "REJECTED", "expiry", "during_post",
                                     "tampered", "remote_revoke", "suspended"])
def test_fiu_control(app_engine, owner_engine, failure):
    tenant = new_id("ten")
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "FIU fixture", {"synthetic": True})
    now = datetime.now(UTC)
    start, end = now - timedelta(days=2), now - timedelta(hours=1)
    cid, sid, key = uuid4(), uuid4(), uuid4()
    calls = []

    def handle(req):
        calls.append(req.url.path)
        if req.url.path == "/v2/consents":
            if failure == "timeout":
                raise httpx.ReadTimeout("unconfirmed")
            host = "invalid.example" if failure == "redirect" else "fiu.setu.co"
            return httpx.Response(201, json={"id": str(cid), "status": "PENDING",
                                            "url": f"https://{host}/v2/consents/webview/{cid}"})
        if req.url.path.endswith("/revoke"):
            assert req.content == b""
            if failure == "revocation_timeout":
                raise httpx.ReadTimeout("unconfirmed")
            return httpx.Response(200, json={"status": "REVOKED"})
        if req.method == "GET":
            if failure == "remote_revoke" and len(calls) > 3:
                return httpx.Response(200, json={"id": str(cid), "status": "REVOKED"})
            expiry = end if failure == "expired" else now + timedelta(hours=1)
            accounts = [{"fipId": "bank", "fiType": "DEPOSIT", "linkRefNumber": "private-account-ref"}]
            if failure == "missing_account":
                accounts = []
            if failure == "multiple_accounts":
                accounts *= 2
            return httpx.Response(200, json={"id": str(cid), "status": "ACTIVE", "detail": {
                "accounts": accounts,
                "consentStart": start.isoformat(), "consentExpiry": expiry.isoformat(), "fiTypes": ["DEPOSIT"],
                "dataRange": {"from": start.isoformat(), "to": end.isoformat()}}})
        assert req.url.path == "/v2/sessions"
        if failure == "during_post":
            control.notification({"type": "CONSENT_STATUS_UPDATE", "consentId": str(cid), "success": True,
                                  "data": {"status": "REVOKED"}})
        return httpx.Response(201, json={**json.loads(req.content), "id": str(sid), "status": "PENDING"})

    with httpx.Client(base_url="https://fiu.setu.co/v2/", transport=httpx.MockTransport(handle)) as client:
        scope = dict(fip_id="wrong" if failure == "other_bank" else "bank",
                     account_ref="other" if failure == "wrong_account" else "private-account-ref")
        control = SetuControl(app_engine, tenant, "fixture", "test:finance", client)
        if failure in ("timeout", "redirect"):
            for _ in range(2):
                with pytest.raises(ValueError):
                    control.create("0000000000", start, end, days=1, key=key)
            assert len(calls) == 1
            return
        grant, _ = control.create("0000000000", start, end, days=1, key=key)
        with pytest.raises(ValueError):
            control.session(replace(grant, tenant="other"), key=uuid4(), **scope)
        with pytest.raises(ValueError):
            control.session(replace(grant, consent_id=uuid4()), key=uuid4(), **scope)
        assert len(calls) == 1
        if failure in ("expired", "other_bank", "wrong_account", "missing_account", "multiple_accounts"):
            with pytest.raises(ValueError):
                control.session(grant, key=uuid4(), **scope)
            assert len(calls) == 2
            return
        if failure == "during_post":
            with pytest.raises(ValueError, match="blocked"):
                control.session(grant, key=uuid4(), **scope)
            with pytest.raises(ValueError):
                control.grant(sid)
            return
        assert control.session(grant, key=uuid4(), **scope) == sid
        restored = replace(control, actor="test:restart")
        assert restored.restore(cid) == grant
        assert restored.grant(sid).account_ref == "private-account-ref"
        if failure == "suspended":
            with tenant_tx(tenant, owner_engine) as c:
                c.execute(text("UPDATE core.tenants SET status='suspended' WHERE tenant_id=:t"), {"t": tenant})
            with pytest.raises(ValueError, match="inactive"):
                restored.grant(sid)
            with pytest.raises(ValueError, match="inactive"):
                restored.session(grant, key=uuid4(), **scope)
            assert len(calls) == 3
            restored.revoke(grant, key=uuid4())
            assert len(calls) == 4
            return
        if failure == "remote_revoke":
            with pytest.raises(ValueError):
                control.session(grant, key=uuid4(), **scope)
            with pytest.raises(ValueError):
                restored.grant(sid)
            return
        if failure == "tampered":
            with tenant_tx(tenant, owner_engine) as c:
                c.execute(text("UPDATE billing.setu_bindings SET ciphertext=set_byte(ciphertext, "
                               "length(ciphertext)-1,get_byte(ciphertext,length(ciphertext)-1) # 1) "
                               "WHERE tenant_id=:t AND kind='session'"), {"t": tenant})
            with pytest.raises(ValueError, match="binding unavailable"):
                restored.grant(sid)
            assert len(calls) == 3
            return
        if failure == "expiry":
            with tenant_tx(tenant, app_engine) as c:
                assert purge_expired(c, tenant, now) == 0
                assert purge_expired(c, tenant, now + timedelta(hours=2)) == 1
                assert purge_expired(c, tenant, now + timedelta(days=2)) == 1
                assert purge_expired(c, tenant, now + timedelta(days=2)) == 0
            with pytest.raises(ValueError):
                restored.grant(sid)
            with pytest.raises(ValueError):
                restored.restore(cid)
            return
        if failure in ("PAUSED", "REVOKED", "EXPIRED", "REJECTED"):
            notice = {"type": "CONSENT_STATUS_UPDATE", "success": True, "consentId": str(cid),
                      "data": {"status": failure}}
            for status in (failure, failure, "ACTIVE"):
                control.notification({**notice, "data": {"status": status}})
            with tenant_tx(tenant, app_engine) as c:
                assert c.scalar(text("SELECT count(*) FROM billing.setu_bindings")) == 0
                assert c.scalar(text("SELECT count(*) FROM audit.records WHERE action='bank.consent.blocked'")) == 1
            with pytest.raises(ValueError):
                restored.grant(sid)
            with pytest.raises(ValueError, match="blocked"):
                restored.restore(cid)
            return
        if failure == "none":
            with tenant_tx(tenant, app_engine) as c:
                rows = c.scalars(text("SELECT ciphertext FROM billing.setu_bindings")).all()
                assert len(rows) == 2
                for raw in rows:
                    for secret in (str(cid), str(sid), "private-account-ref", "0000000000"):
                        assert secret.encode() not in bytes(raw)
            other = new_id("ten")
            with tenant_tx(other, app_engine) as c:
                create_tenant(c, other, "Second FIU fixture", {"synthetic": True})
                assert not c.scalar(text("SELECT count(*) FROM billing.setu_bindings"))
            for wrong in (replace(control, tenant=other), replace(control, product="other")):
                with pytest.raises(ValueError):
                    wrong.grant(sid)
                with pytest.raises(ValueError):
                    wrong.restore(cid)
        if failure == "revocation_timeout":
            with pytest.raises(ValueError):
                control.revoke(grant, key=uuid4())
        else:
            control.revoke(grant, key=uuid4())
        with pytest.raises(ValueError, match="blocked"):
            control.session(grant, key=uuid4(), **scope)
        assert len(calls) == 4
        with pytest.raises(ValueError):
            restored.grant(sid)
