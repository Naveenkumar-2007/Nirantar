from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from nirantar.db.session import tenant_tx
from nirantar.evals.copilot import seed
from nirantar.recovery.history import failure_report
from nirantar.recovery.queue import build

pytestmark = pytest.mark.integration


def test_ambiguous_captures_excluded_from_history_and_queue_rates(app_engine):
    now = datetime.now(UTC)
    tenant = seed(app_engine, now)
    mature = now + timedelta(days=14)
    with tenant_tx(tenant, app_engine) as c:
        assert failure_report(c, mature)["totals"]["recovered"] == 1
        c.execute(text("UPDATE billing.payments SET capture_observed_at=:at WHERE status='captured'"),
                  {"at": now - timedelta(days=3)})
        assert failure_report(c, mature)["totals"]["recovered"] == 0
        c.execute(text("UPDATE billing.payments SET capture_observed_at=:at WHERE status='captured'"),
                  {"at": now})
        assert failure_report(c, mature)["totals"]["recovered"] == 1
        c.execute(text("""
            INSERT INTO billing.payments (tenant_id,payment_id,provider,provider_payment_id,debit_id,
                customer_id,amount_minor,currency,status,method,provider_created_at,capture_observed_at)
            SELECT tenant_id,'pay_duplicate',provider,'provider_duplicate',debit_id,
                customer_id,amount_minor,currency,status,method,provider_created_at,capture_observed_at
            FROM billing.payments WHERE status='captured'
        """))
        report = failure_report(c, mature)
        assert report["totals"]["recovered_minor"] == 0
        assert report["totals"]["failures"] == 3
        assert build(c, mature)["history"]["overall_recovery_rate"] == 0


def test_failure_history_requires_identical_follow_up_and_current_evidence(app_engine):
    now = datetime.now(UTC)
    tenant = seed(app_engine, now)
    with tenant_tx(tenant, app_engine) as c:
        early = failure_report(c, now)
        assert early["awaiting_window"] == 3 and early["rate"] is None
        assert all(i["probability"] is None for i in build(c, now)["items"] if i["kind"] == "failed_debit")
        mature = now + timedelta(days=11)
        assert failure_report(c, mature, days=13)["totals"]["failures"] == 0
        report = failure_report(c, mature, days=14)
        assert report["rate"] == pytest.approx(1 / 3)
        assert report["totals"]["principal_minor"] == 325_000
        assert report["totals"]["recovered_minor"] == 200_000
        assert build(c, mature)["history"]["overall_recovery_rate"] == report["rate"]
        c.execute(text("UPDATE billing.payments SET capture_observed_at=:later "
                       "WHERE tenant_id=:tenant AND status='captured'"), {"tenant": tenant, "later": mature})
        assert failure_report(c, mature)["totals"]["recovered"] == 1
        c.execute(text("UPDATE billing.payments SET capture_observed_at=:later "
                       "WHERE tenant_id=:tenant AND status='captured'"),
                  {"tenant": tenant, "later": mature + timedelta(seconds=1)})
        assert failure_report(c, mature + timedelta(days=1))["totals"]["recovered"] == 0
        c.execute(text("UPDATE billing.payments SET capture_observed_at=:now, amount_minor=1 "
                       "WHERE tenant_id=:tenant AND status='captured'"), {"tenant": tenant, "now": now})
        assert failure_report(c, mature)["rate"] == 0
        assert build(c, mature)["history"]["overall_recovery_rate"] == 0


def test_provider_hold_cannot_be_selected_for_a_batch(app_engine):
    from nirantar.recovery.batch import BatchError, _pick

    now = datetime.now(UTC)
    tenant = seed(app_engine, now)
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("UPDATE billing.subscriptions SET collection_method='provider_subscription'"))
        c.execute(text("UPDATE billing.payments SET provider_created_at=:now WHERE status='failed'"), {"now": now})
        rows = [x for x in build(c, now)["items"] if x["kind"] == "failed_debit"]
        assert rows and all(x["state"] == "provider_hold" and x["action"] is None for x in rows)
        with pytest.raises(BatchError, match="nothing to do"):
            _pick(c, [rows[0]["item_id"]], now)
        later = now + timedelta(days=4)
        assert _pick(c, [rows[0]["item_id"]], later)[0]["action"] == "payment_link_whatsapp"
        c.execute(text("UPDATE billing.subscriptions SET status='cancelled'"))
        with pytest.raises(BatchError, match="nothing to do"):
            _pick(c, [rows[0]["item_id"]], later)
