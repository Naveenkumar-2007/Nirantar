from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from sqlalchemy import text

from nirantar.db.session import tenant_tx
from nirantar.evals.copilot import seed
from nirantar.ml.action_eval import REPLIES, RETRIES, evaluate, report

pytestmark = pytest.mark.integration


def test_observed_actions_use_matched_evidence_and_isolated_replies(app_engine):
    now = datetime.now(UTC)
    tenant = seed(app_engine, now)
    with tenant_tx(tenant, app_engine) as c:
        params = {"tenant": tenant, "now": datetime.now(UTC)}
        c.execute(text("""
            INSERT INTO billing.debit_attempts
            (tenant_id,debit_id,attempt,kind,planned_for,reason,charged_at,provider_payment_id,
             status,created_at,updated_at)
            SELECT tenant_id,debit_id,2,'retry',capture_observed_at,'fixture',capture_observed_at,
                   provider_payment_id,'captured',capture_observed_at,capture_observed_at
            FROM billing.payments WHERE tenant_id=:tenant AND status='captured'
        """), params)
        assert c.execute(text(RETRIES), params).one().outcome
        c.execute(text("""
            INSERT INTO billing.debit_attempts
            (tenant_id,debit_id,attempt,kind,planned_for,reason,charged_at,provider_payment_id,
             status,created_at,updated_at)
            SELECT tenant_id,debit_id,3,'retry',planned_for,'ambiguous',charged_at,provider_payment_id,
                   status,created_at,updated_at FROM billing.debit_attempts WHERE tenant_id=:tenant AND attempt=2
        """), params)
        assert not c.execute(text(RETRIES), params).first()
        c.execute(text("UPDATE billing.debit_attempts SET provider_payment_id=NULL WHERE attempt=3 AND tenant_id=:tenant"),
                  params)
        assert c.execute(text(RETRIES), params).one().outcome
        c.execute(text("UPDATE billing.payments SET amount_minor=1 WHERE tenant_id=:tenant"), params)
        assert not c.execute(text(RETRIES), params).first()
        for i, (customer, direction, hours) in enumerate([
            ("a", "outbound", 50), ("a", "inbound", 49), ("b", "outbound", 49),
            ("b", "outbound", 48), ("c", "outbound", 23), ("d", "outbound", 80),
        ]):
            c.execute(text("""
                INSERT INTO comms.messages
                (tenant_id,message_id,customer_id,channel,direction,kind,status,created_at,updated_at)
                VALUES (:tenant,:id,:customer,'whatsapp',:direction,'text',:status,:at,:at)
            """), {**params, "id": str(i), "customer": customer, "direction": direction,
                   "status": "delivered" if direction == "outbound" else "received",
                   "at": now - timedelta(hours=hours)})
        assert sorted(r.outcome for r in c.execute(text(REPLIES), params)) == [False, True]
        late = now + timedelta(hours=2)
        c.execute(text("UPDATE comms.messages SET updated_at=:late WHERE tenant_id=:tenant AND message_id='1'"),
                  {**params, "late": late})
        assert [r.outcome for r in c.execute(text(REPLIES), params)] == [False]
        observed = c.execute(text(REPLIES), {**params, "now": late})
        assert [r.known for r in observed if r.outcome] == [late]
        assert all(r["status"] == "not_ready" for r in report(c, tenant, params["now"]).values())
        assert not c.execute(text(REPLIES), {**params, "tenant": "other"}).first()


def test_timing_fit_purges_unobserved_outcomes():
    times = pd.date_range("2025-01-01", periods=200, freq="12h", tz="UTC")
    rows = pd.DataFrame({"sent": times, "known": times + timedelta(days=1), "category": "text",
                         "outcome": [True, False, False, True] * 50})
    result = evaluate(rows)
    assert result["status"] == "evaluated" and result["overlap"] == 2
    assert result["train"] == 158 and result["test"] == 40
    assert 0 <= result["model"]["brier"] <= 1
    assert result["category_only_brier"] == pytest.approx(result["prior_brier"])
    assert result["timing_brier_improvement"] == pytest.approx(result["category_only_brier"] - result["model"]["brier"])
