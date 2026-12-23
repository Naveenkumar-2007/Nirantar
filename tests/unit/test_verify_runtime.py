import httpx
import pytest

from nirantar.core.build import MIGRATION, identity
from scripts.ops.verify_runtime import verify, web_digest


@pytest.mark.parametrize("change", [
    {}, {"service": "nirantar-api"}, {"source_sha256": "old"}, {"build": "other-release"},
    {"environment": "other-environment"}, {"migration": "0039"}, {"stale": True}, {"pending_alerts": 1},
    {"source": "old"}, {"api_source": "old"},
    {"docs": "unexpected"}, {"paths": {}},
])
def test_runtime_requires_matching_services_and_fresh_watchdog(change):
    def serve(request):
        if request.url.path == "/docs":
            return httpx.Response(200, text=change.get("docs", "swagger-ui"))
        if request.url.path == "/version":
            data = (identity("nirantar-api") if request.url.port == 18080
                    else {**identity("nirantar-services"), **change})
            return httpx.Response(200, json=data)
        return httpx.Response(200, json={
            "/ready": {"ready": True, "migration": MIGRATION},
            "/health": {"status": "ok"},
            "/ops/health": {"stale": False, "pending_alerts": 0, **change},
            "/welcome": {},
            "/openapi.json": {"paths": change.get("paths", {"/v1/finance/payments/{payment_id}/recheck": {}})},
            "/api/runtime": {"build": identity("nirantar-api")["build"], "source": web_digest(),
                             "api_source": identity("nirantar-api")["source_sha256"], **change},
        }[request.url.path])

    with httpx.Client(transport=httpx.MockTransport(serve)) as client:
        assert verify(client, 18080, 18090, 3010)["ok"] is (not change)
