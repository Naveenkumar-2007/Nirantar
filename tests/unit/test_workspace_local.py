"""Local review never authorizes operational mutations or platform access."""

from scripts.workspace_local import permitted


def test_review_routes() -> None:
    assert permitted("GET", "/ready")
    assert permitted("GET", "/v1/businesses")
    assert permitted("POST", "/v1/businesses")
    for method in ("GET", "POST", "DELETE", "PATCH"):
        assert not permitted(method, "/v1/platform/tenants")
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        for path in ("/v1/businesses/", "/v1/payments", "/v1/approvals", "/v1/integrations", "/webhooks"):
            assert not permitted(method, path)
