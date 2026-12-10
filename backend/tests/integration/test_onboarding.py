"""Company profile, risk-factor settings, and onboarding advance tests."""

from __future__ import annotations

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from supplymind.clock import FrozenClock
from tests.integration.test_catalog import _create_product, _create_vendor, _headers
from tests.integration.test_identity import (
    _START,
    _as,
    _csrf,
    _register,
    make_client,
)


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    with make_client(database_url, clock) as (api, _clock):
        yield api


def _auth(client: TestClient, name: str = "Onboard Co") -> dict[str, object]:
    body, cookie = _register(client, name=name)
    _as(client, cookie)
    return body


def test_company_profile_patch_and_settings_risk_factors(client: TestClient) -> None:
    auth = _auth(client)
    incomplete = client.get("/api/v1/onboarding")
    assert incomplete.status_code == 200
    assert incomplete.json()["step"] == "company"
    assert incomplete.json()["can_advance"] is False
    assert "company_profile_incomplete" in incomplete.json()["blocking_reasons"]

    patched = client.patch(
        "/api/v1/workspace",
        headers=_headers(auth),
        json={"industry": "Retail", "size_band": "11-50"},
    )
    assert patched.status_code == 200
    assert patched.json()["industry"] == "Retail"
    assert patched.json()["size_band"] == "11-50"
    assert patched.json()["name"] == "Onboard Co"

    ready = client.get("/api/v1/onboarding")
    assert ready.json()["can_advance"] is True
    assert ready.json()["checklist"]["company_profile_complete"] is True

    settings = client.patch(
        "/api/v1/workspace/settings",
        headers=_headers(auth),
        json={"enabled_risk_factors": ["seasonality", "vendor_reliability", "fx_rate", "fx_rate"]},
    )
    assert settings.status_code == 200
    assert settings.json()["enabled_risk_factors"] == [
        "vendor_reliability",
        "fx_rate",
        "seasonality",
    ]
    assert settings.json()["notification_prefs"]["cooldown_hours"] == 24

    rejected = client.patch(
        "/api/v1/workspace/settings",
        headers=_headers(auth),
        json={"enabled_risk_factors": ["not_a_factor"]},
    )
    assert rejected.status_code == 422


def test_onboarding_advance_happy_path(client: TestClient) -> None:
    auth = _auth(client, name="Flow Co")
    assert client.post("/api/v1/onboarding/advance", headers=_headers(auth)).status_code == 409

    client.patch(
        "/api/v1/workspace",
        headers=_headers(auth),
        json={"industry": "Distribution", "size_band": "1-10"},
    )
    step = client.post("/api/v1/onboarding/advance", headers=_headers(auth))
    assert step.status_code == 200
    assert step.json()["step"] == "vendors"

    blocked_vendors = client.post("/api/v1/onboarding/advance", headers=_headers(auth))
    assert blocked_vendors.status_code == 409
    assert blocked_vendors.json()["error"]["code"] == "onboarding_incomplete"

    vendor = _create_vendor(client, auth)
    assert client.post("/api/v1/onboarding/advance", headers=_headers(auth)).json()["step"] == (
        "products"
    )

    product = _create_product(client, auth, sku="SKU-1")
    linked = client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    assert linked.status_code == 200
    assert client.post("/api/v1/onboarding/advance", headers=_headers(auth)).json()["step"] == (
        "sales_history"
    )

    # Optional sales step may always advance.
    assert client.post("/api/v1/onboarding/advance", headers=_headers(auth)).json()["step"] == (
        "risk_factors"
    )

    client.patch(
        "/api/v1/workspace/settings",
        headers=_headers(auth),
        json={"enabled_risk_factors": ["vendor_reliability"]},
    )
    finished = client.post("/api/v1/onboarding/advance", headers=_headers(auth))
    assert finished.status_code == 200
    assert finished.json()["step"] == "finish"
    assert finished.json()["completed_at"] is not None
    assert finished.json()["can_advance"] is False

    again = client.post("/api/v1/onboarding/advance", headers=_headers(auth))
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "onboarding_completed"

    workspace = client.get("/api/v1/workspace")
    assert workspace.json()["onboarding_step"] == "finish"
    assert workspace.json()["onboarding_completed_at"] is not None


def test_onboarding_isolation_and_csrf(client: TestClient) -> None:
    first, first_cookie = _register(client, name="Alpha")
    second, second_cookie = _register(client, name="Beta")
    _as(client, first_cookie)
    client.patch(
        "/api/v1/workspace",
        headers={"X-CSRF-Token": _csrf(first)},
        json={"industry": "Retail", "size_band": "1-10"},
    )
    own = client.get("/api/v1/onboarding")
    assert own.status_code == 200
    assert own.json()["checklist"]["company_profile_complete"] is True

    _as(client, second_cookie)
    other = client.get(
        "/api/v1/onboarding",
        params={"workspace_id": first["workspace"]["id"]},  # type: ignore[index]
    )
    assert other.status_code == 200
    assert other.json()["checklist"]["company_profile_complete"] is False

    blocked = client.post(
        "/api/v1/onboarding/advance",
        headers={"X-CSRF-Token": _csrf(first)},
    )
    assert blocked.status_code == 403

    missing = client.post("/api/v1/onboarding/advance")
    assert missing.status_code == 403

    client.cookies.clear()
    assert client.get("/api/v1/onboarding").status_code == 401


def test_workspace_patch_rejects_client_workspace_id(client: TestClient) -> None:
    auth = _auth(client)
    response = client.patch(
        "/api/v1/workspace",
        headers=_headers(auth),
        json={
            "industry": "Retail",
            "size_band": "1-10",
            "workspace_id": str(uuid4()),
        },
    )
    assert response.status_code == 422
