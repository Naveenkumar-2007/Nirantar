from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from nirantar.ops import watchdog
from nirantar.services.runner import Services, health_app


def test_delivery_retries_latest_transition_and_reports_stale_checks(monkeypatch):
    statuses = iter([503, 200, 429, 204])
    sent = []

    def deliver(request):
        sent.append(request.content)
        return httpx.Response(next(statuses))

    check = {"name": "probe", "severity": "critical", "value": 1, "red": True, "explain": "problem"}
    monkeypatch.setattr(watchdog, "evaluate", lambda conn: [dict(check)])
    wd = watchdog.Watchdog(create_engine("sqlite://"), webhook="https://example.invalid/ops",
                           client=httpx.Client(transport=httpx.MockTransport(deliver)))
    client = TestClient(health_app(Services(), wd))
    assert client.get("/ops/health").status_code == 503
    assert "nirantar_watchdog_last_run_timestamp 0" in wd.prometheus()
    wd.run_once()
    assert wd.alerts_sent == 0 and wd.delivery_failures == 1
    assert client.get("/ops/health").json()["pending_alerts"] == 1
    wd.run_once()
    wd.run_once()
    assert len(sent) == 2 and sent[0] == sent[1] and wd.alerts_sent == 1
    assert client.get("/ops/health").status_code == 503
    check.update(red=False, value=0)
    wd.run_once()
    assert "nirantar_watchdog_pending_alerts 1" in wd.prometheus()
    wd.run_once()
    assert not wd.pending and wd.delivery_failures == 2 and b"recovered" in sent[-1]
    assert client.get("/ops/health").status_code == 200
    wd.checked_at = datetime.now(UTC) - timedelta(minutes=16)
    assert client.get("/ops/health").status_code == 503
