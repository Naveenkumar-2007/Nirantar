"""The pilot requires verified identity, explicit operator scope and two distinct factors."""

from typing import Any

import pytest

from nirantar.security.oidc import pilot_operator


@pytest.mark.parametrize("changes", [
    {"amr": None}, {"amr": ["pwd"]}, {"amr": ["otp"]}, {"amr": "pwd otp"},
    {"amr": ["pwd", "otp", {}]}, {"email_verified": False}, {"email_verified": "true"},
    {"sub": "tenant-user"}, {"azp": "another-client"},
])
def test_operator_denial(changes: dict[str, Any]) -> None:
    token = {"sub": "founder", "azp": "nirantar-dashboard", "email_verified": True, "amr": ["pwd", "otp"]}
    assert not pilot_operator({**token, **changes}, "founder")
    assert not pilot_operator(token, None)


def test_verified_operator() -> None:
    assert pilot_operator(
        {"sub": "founder", "azp": "nirantar-dashboard", "email_verified": True, "amr": ["pwd", "otp"]},
        "founder",
    )
