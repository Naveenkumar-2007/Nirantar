from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from nirantar.payments.setu import DepositGrant, _fetch_credits


@pytest.mark.parametrize("case", ["valid", "revoked", "expired", "tenant", "partial", "wrong_bank",
                                 "wrong_consent", "wrong_session", "outside", "precision", "duplicate",
                                 "missing_utr", "redirect", "timeout", "no_account"])
def test_deposit_session(case):
    now = datetime.now(UTC)
    grant = DepositGrant("merchant", uuid4(), uuid4(), "bank", "linked", now - timedelta(days=2),
                         now, now if case == "expired" else now + timedelta(hours=1), case != "revoked")
    row = {"txnId": "entry", "amount": "1.001" if case == "precision" else "103.9", "type": "CREDIT",
           "transactionTimestamp": (now + timedelta(days=1) if case == "outside" else now).isoformat()}
    rows = [row, row] if case == "duplicate" else [row, {**row, "type": "DEBIT", "txnId": "debit"}]
    account = {"linkedAccRef": "linked", "type": "deposit", "summary": {"currency": "INR"},
               "transactions": {"transaction": rows}, "profile": {"secret": "excluded"}}
    details = {"linkRefNumber": "linked", "status": "DELIVERED", "data": {"account": account}}
    called = []

    def serve(request):
        called.append(request)
        assert request.method == "GET" and request.url.path == f"/v2/sessions/{grant.session_id}"
        if case == "timeout":
            raise httpx.ReadTimeout("test")
        if case == "redirect":
            return httpx.Response(302, headers={"location": "https://invalid.example/"})
        return httpx.Response(200, json={
            "id": str(uuid4() if case == "wrong_session" else grant.session_id),
            "consentId": str(uuid4() if case == "wrong_consent" else grant.consent_id),
            "status": "PARTIAL" if case == "partial" else "COMPLETED", "format": "json",
            "dataRange": {"from": grant.start.isoformat(), "to": grant.end.isoformat()},
            "fips": [{"fipID": "other" if case == "wrong_bank" else "bank",
                      "accounts": [] if case == "no_account" else [details]}]})

    with httpx.Client(base_url="https://example.setu.co/v2/", transport=httpx.MockTransport(serve)) as client:
        def read():
            return _fetch_credits(client, grant, tenant="other" if case == "tenant" else grant.tenant,
                                 now=now, utr_by_transaction={} if case == "missing_utr" else {"entry": "ref"})

        if case == "valid":
            credit, = read()
            assert credit.amount_minor == 10390 and credit.utr == "ref"
        else:
            with pytest.raises(ValueError):
                read()
        assert len(called) == (0 if case in ("expired", "revoked", "tenant") else 1)
