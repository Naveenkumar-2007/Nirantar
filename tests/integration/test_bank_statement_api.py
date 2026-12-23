import hashlib
import json

from fastapi.testclient import TestClient
from sqlalchemy import text

from nirantar.api.app import create_app
from nirantar.api.deps import Services
from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.security.keys import create_principal, issue_api_key
from scripts.ops.normalize_statement import normalize_statement


def test_finance_statement_permissions_integrity_and_isolation(app_engine):
    client = TestClient(create_app(Services(engine=app_engine)))
    tenant, other = new_id("ten"), new_id("ten")
    for tid in (tenant, other):
        with tenant_tx(tid, app_engine) as c:
            create_tenant(c, tid, "Finance test", {"synthetic": True})

    def headers(tid, role):
        principal = create_principal(app_engine, tid, "test", "user", [role])
        return {"Authorization": "Bearer " + issue_api_key(app_engine, tid, principal).plaintext}

    sid = new_id("recon")
    report = {"items": [{"entity_id": "p1", "type": "payment", "settlement_id": "s1", "settled": True,
                         "settlement_utr": "ref", "currency": "INR", "credit": 120, "debit": 0}]}
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("INSERT INTO billing.settlement_snapshots "
                       "(tenant_id,snapshot_id,provider,year,month,content_hash,report) "
                       "VALUES (:t,:id,'test',2026,12,'hash',CAST(:r AS jsonb))"),
                  {"t": tenant, "id": sid, "r": json.dumps(report)})
    path = f"/v1/finance/settlements/snapshots/{sid}/match-bank"
    csv = normalize_statement("ID,Reference,Cr,Dr\na,ref,1,\nb,ref,0.20,\nc,,0,4",
                              ("ID", "Reference", "Cr", "Dr"))
    body = {"statement_csv": csv, "approved_splits": [["a", "b"]], "evidence_ref": "test-statement"}
    assert client.post(path, headers=headers(other, "finance_approver"), json=body).status_code == 404
    assert client.post(path, headers=headers(tenant, "viewer"), json=body).status_code == 403
    auth = headers(tenant, "finance_approver")
    assert client.post(path, headers=auth, json={**body, "credits": [{}]}).status_code == 422
    response = client.post(path, headers=auth, json=body)
    assert response.status_code == 200
    result = response.json()
    assert result["all_matched"] and not result["bank_statement_verified"]
    assert result["evidence_sha256"] == hashlib.sha256(csv.encode()).hexdigest()
    assert result["requires_review"] and result["local_exceptions"] == ["p1"]
    assert client.post(path, headers=auth, json=body).json() == result
    history = path.replace("match-bank", "bank-comparisons")
    assert client.get(history, headers=headers(other, "finance_approver")).status_code == 404
    assert client.get(history, headers=headers(tenant, "viewer")).status_code == 403
    items = client.get(history, headers=auth).json()["items"]
    assert len(items) == 1 and items[0]["comparison_id"] == result["comparison_id"]
    assert items[0]["result"]["items"][0]["amount_minor_by_entry"] == {"a": 100, "b": 20}
    revised = {**body, "statement_csv": csv.replace("100", "90").replace(",20", ",30")}
    review = client.post(path, headers=auth, json=revised).json()
    assert not review["all_matched"] and review["items"][0]["status"] == "bank_evidence_conflict"
    assert review["items"][0]["prior_snapshot_id"] == sid
    assert client.post(path, headers=auth, json=body).json() == result
    queue = "/v1/finance/settlements/bank-review"
    assert client.get(queue, headers=headers(tenant, "viewer")).status_code == 403
    assert client.get(queue, headers=headers(other, "finance_approver")).json()["items"] == []
    page = client.get(queue, headers=auth).json()
    assert len(page["items"]) == 1 and page["next_offset"] is None
    item = page["items"][0]
    assert item["comparison_id"] == review["comparison_id"]
    assert item["reasons"] == {"local_exceptions": 1, "bank_evidence_conflict": 1}
    assert "result" not in item and "evidence_ref" not in item
    with tenant_tx(other, app_engine) as c:
        assert c.execute(text("SELECT 1 FROM billing.bank_comparisons")).first() is None


def test_bank_credit_cannot_clear_two_settlements(app_engine):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    client = TestClient(create_app(Services(engine=app_engine)))
    tenant = new_id("ten")
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Reused credit", {"synthetic": True})
    pid = create_principal(app_engine, tenant, "finance", "user", ["finance_approver"])
    headers = {"Authorization": "Bearer " + issue_api_key(app_engine, tenant, pid).plaintext}

    def snapshot(settlement, utr="ref", payment="p"):
        sid = new_id("recon")
        report = {"items": [{"entity_id": payment, "type": "payment", "settlement_id": settlement, "settled": True,
                             "match": "matched", "settlement_utr": utr, "currency": "INR", "credit": 120, "debit": 0}]}
        with tenant_tx(tenant, app_engine) as c:
            c.execute(text("INSERT INTO billing.settlement_snapshots "
                           "(tenant_id,snapshot_id,provider,year,month,content_hash,report) "
                           "VALUES (:t,:id,'test',2026,12,:id,CAST(:r AS jsonb))"),
                      {"t": tenant, "id": sid, "r": json.dumps(report)})
        return f"/v1/finance/settlements/snapshots/{sid}/match-bank"

    def submit(path, entry="a", utr="ref"):
        body = {"statement_csv": f"entry_id,utr,currency,amount_minor\n{entry},{utr},INR,120",
                "evidence_ref": "finance-export"}
        response = client.post(path, headers=headers, json=body)
        assert response.status_code == 200
        return response.json()

    paths = [snapshot("s1"), snapshot("s2")]
    barrier = Barrier(2)

    def simultaneous(path):
        barrier.wait(timeout=10)
        return submit(path)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(simultaneous, paths))
    assert sum(r["all_matched"] for r in results) == 1
    winner = next(i for i, r in enumerate(results) if r["all_matched"])
    accepted, conflict = results[winner], results[1 - winner]
    assert conflict["requires_review"] and not conflict["bank_statement_verified"]
    assert conflict["items"][0]["status"] == "bank_evidence_conflict"
    assert conflict["items"][0]["prior_comparison_id"] == accepted["comparison_id"]
    assert conflict["items"][0]["prior_snapshot_id"] == accepted["snapshot_id"]
    for path, original in zip(paths, results, strict=True):
        assert submit(path) == original
    same = f"s{winner + 1}"
    assert submit(snapshot(same))["all_matched"]
    assert not submit(snapshot(same, payment="changed"))["all_matched"]
    assert not submit(snapshot("s3"), entry="renamed")["all_matched"]
    assert not submit(snapshot("s4", "other"), utr="other")["all_matched"]
    assert submit(snapshot("s5", "other"), entry="b", utr="other")["all_matched"]
    queue = "/v1/finance/settlements/bank-review?limit=2"
    first = client.get(queue, headers=headers).json()
    assert first["next_offset"] == 2
    second = client.get(queue + "&offset=2", headers=headers).json()
    assert second["next_offset"] is None
    assert len({row["snapshot_id"] for row in first["items"] + second["items"]}) == 4
    correction = snapshot("s6", "new-transfer")
    incorrect = submit(correction, entry="a", utr="new-transfer")
    assert incorrect["requires_review"]
    corrected = submit(correction, entry="c", utr="new-transfer")
    assert corrected["all_matched"] and not corrected["requires_review"]
    assert submit(correction, entry="a", utr="new-transfer") == incorrect
    current = client.get("/v1/finance/settlements/bank-review", headers=headers).json()["items"]
    assert len(current) == 4 and all(r["snapshot_id"] != corrected["snapshot_id"] for r in current)
    history = client.get(correction.replace("match-bank", "bank-comparisons"), headers=headers).json()["items"]
    assert [r["comparison_id"] for r in history] == [corrected["comparison_id"], incorrect["comparison_id"]]


def test_fiu_rechecks_consent_before_persisting_and_rejects_stale_data(app_engine, monkeypatch):
    from dataclasses import replace
    from datetime import UTC, datetime, timedelta
    from uuid import uuid4

    import httpx
    import pytest

    from nirantar.payments.setu import DepositGrant, reconcile_session

    t, sid, now = new_id("ten"), new_id("recon"), datetime.now(UTC)
    grant = DepositGrant(t, uuid4(), uuid4(), "bank", "account", now - timedelta(days=1),
                         now, now + timedelta(hours=2), True)
    dates = {"from": grant.start.isoformat(), "to": now.isoformat()}
    with tenant_tx(t, app_engine) as c:
        create_tenant(c, t, "Synthetic", {"synthetic": True})
        report = {"items": [{"entity_id": "p", "type": "payment", "settlement_id": "s", "settled": True,
                             "match": "matched", "settlement_utr": "utr", "credit": 150, "debit": 0, "currency": "INR"}]}
        c.execute(text("INSERT INTO billing.settlement_snapshots (tenant_id,snapshot_id,provider,year,month,"
                       "content_hash,report) VALUES (:t,:s,'test',2026,12,'hash',CAST(:r AS jsonb))"),
                  {"t": t, "s": sid, "r": json.dumps(report)})
    # Lost scope during a read, valid read, replay, then local revocation during matching.
    statuses = iter(["ACTIVE", "ACTIVE", "PENDING"] + ["ACTIVE", "ACTIVE"] * 4)
    calls = []

    def serve(req):
        calls.append(req.method)
        if req.url.path == "/v2/consents":
            return httpx.Response(201, json={"id": str(grant.consent_id), "status": "PENDING",
                "url": f"https://example.setu.co/v2/consents/webview/{grant.consent_id}"})
        if req.url.path == "/v2/sessions":
            return httpx.Response(201, json={**json.loads(req.content), "id": str(grant.session_id),
                                             "status": "PENDING"})
        if "consents" in req.url.path:
            return httpx.Response(200, json={"id": str(grant.consent_id), "status": next(statuses),
                "detail": {"fiTypes": ["DEPOSIT"], "consentStart": dates["from"], "dataRange": dates,
                           "accounts": [{"fipId": "bank", "fiType": "DEPOSIT", "linkRefNumber": "account"}],
                           "consentExpiry": grant.expires.isoformat()}})
        account = {"linkedAccRef": "account", "type": "deposit", "summary": {"currency": "INR"},
                   "transactions": {"transaction": [{"txnId": "id", "amount": "1.50", "type": "CREDIT",
                                                      "transactionTimestamp": dates["to"]}]}}
        return httpx.Response(200, json={"id": str(grant.session_id), "status": "COMPLETED", "format": "json",
            "consentId": str(grant.consent_id), "dataRange": dates, "fips": [{"fipID": "bank", "accounts": [
                {"status": "DELIVERED", "linkRefNumber": "account", "data": {"account": account}}]}]})

    with httpx.Client(base_url="https://example.setu.co/v2/", transport=httpx.MockTransport(serve)) as client:
        from nirantar.payments.setu_consent import SetuControl

        control = SetuControl(app_engine, t, "test-product", "test", client)
        consent, _ = control.create("0000000000", grant.start, grant.end, days=1, key=uuid4())
        session = control.session(consent, key=uuid4(), fip_id="bank", account_ref="account")
        assert control.grant(session) == grant
        assert len(calls) == 3
        for forged in (replace(grant, account_ref="other"), replace(grant, session_id=uuid4()),
                       replace(grant, expires=grant.expires + timedelta(days=1))):
            with pytest.raises(ValueError, match="outside approved scope"):
                reconcile_session(app_engine, client, forged, tenant=t, actor="test", product="test-product",
                                  snapshot_id=sid, utr_by_transaction={"id": "utr"}, max_age=timedelta(hours=1))
        assert len(calls) == 3

        def read(at):
            return reconcile_session(app_engine, client, grant, tenant=t, actor="test",
                                     product="test-product", snapshot_id=sid,
                                     utr_by_transaction={"id": "utr"}, max_age=timedelta(minutes=10), clock=lambda: at)

        with pytest.raises(ValueError):
            read(now + timedelta(hours=1))
        with pytest.raises(ValueError):
            read(now)
        with tenant_tx(t, app_engine) as c:
            assert not c.scalar(text("SELECT count(*) FROM billing.bank_comparisons"))
        result = control.reconcile(session, snapshot_id=sid, utr_by_transaction={"id": "utr"},
                                   max_age=timedelta(minutes=10))
        assert result["all_matched"] and not result["requires_review"] and not result["bank_statement_verified"]
        assert read(now) == result
        from nirantar.audit.chain import AuditChain
        from nirantar.db.stores import SqlAuditStore
        from nirantar.payments import setu

        compare = setu.match_credits
        at = [now]

        def expire_during_match(*args, **kwargs):
            at[0] = grant.expires
            return compare(*args, **kwargs)

        monkeypatch.setattr(setu, "match_credits", expire_during_match)
        with pytest.raises(ValueError, match="expired evidence"):
            reconcile_session(app_engine, client, grant, tenant=t, actor="test", product="test-product",
                              snapshot_id=sid, utr_by_transaction={"id": "different"}, max_age=timedelta(days=1),
                              clock=lambda: at[0])

        def revoke_during_match(*args, **kwargs):
            with tenant_tx(t, app_engine) as c:
                AuditChain(SqlAuditStore(c)).append(t, "test", "bank.consent.blocked", str(grant.consent_id))
            return compare(*args, **kwargs)

        monkeypatch.setattr(setu, "match_credits", revoke_during_match)
        with pytest.raises(ValueError, match="blocked locally"):
            read(now)
        with tenant_tx(t, app_engine) as c:
            assert c.scalar(text("SELECT count(*) FROM billing.bank_comparisons")) == 1

        # A CSV upload must not reassign the FIU comparison's UTR to a different settlement.
        second = new_id("recon")
        report["items"][0]["settlement_id"] = "second"
        with tenant_tx(t, app_engine) as c:
            c.execute(text("INSERT INTO billing.settlement_snapshots (tenant_id,snapshot_id,provider,year,month,"
                           "content_hash,report) VALUES (:t,:s,'test',2026,12,'second',CAST(:r AS jsonb))"),
                      {"t": t, "s": second, "r": json.dumps(report)})
        pid = create_principal(app_engine, t, "finance", "user", ["finance_approver"])
        headers = {"Authorization": "Bearer " + issue_api_key(app_engine, t, pid).plaintext}
        api = TestClient(create_app(Services(engine=app_engine)))
        conflict = api.post(f"/v1/finance/settlements/snapshots/{second}/match-bank", headers=headers, json={
            "statement_csv": "entry_id,utr,currency,amount_minor\nrename,utr,INR,150",
            "evidence_ref": "second-export"}).json()
        assert conflict["requires_review"] and not conflict["all_matched"]
        assert conflict["items"][0]["prior_comparison_id"] == result["comparison_id"]
