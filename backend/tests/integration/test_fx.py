"""FX status/manual routes require auth; manual entry persists with provenance."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from supplymind.clock import FrozenClock
from tests.integration.test_catalog import _headers
from tests.integration.test_identity import _START, _as, _register, make_client


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    with make_client(database_url, clock) as (api, _clock):
        yield api


def test_fx_routes_require_auth(client: TestClient) -> None:
    assert client.get("/api/v1/fx/status").status_code == 401
    assert client.post("/api/v1/fx/refresh", json={}).status_code == 401
    assert (
        client.post(
            "/api/v1/fx/manual",
            json={
                "rate": "1400",
                "observed_on": "2026-12-09",
                "rate_type": "official_nfem",
            },
        ).status_code
        == 401
    )


def test_fx_manual_entry_and_status(client: TestClient) -> None:
    body, cookie = _register(client, name="FX Co")
    _as(client, cookie)
    headers = _headers(body)
    create = client.post(
        "/api/v1/fx/manual",
        headers=headers,
        json={
            "rate": "1393.6736",
            "observed_on": "2026-12-09",
            "rate_type": "official_nfem",
            "note": "manual seed for tests",
        },
    )
    assert create.status_code == 200, create.text
    payload = create.json()
    assert payload["available"] is True
    assert payload["rate_type"] == "official_nfem"
    assert payload["source"] == "manual"
    assert Decimal(payload["rate"]) == Decimal("1393.6736")

    status = client.get("/api/v1/fx/status", headers=headers)
    assert status.status_code == 200
    assert status.json()["observed_on"] == "2026-12-09"

    bare = client.post("/api/v1/fx/refresh")
    assert bare.status_code in {401, 403}
    refresh = client.post("/api/v1/fx/refresh", headers=headers)
    assert refresh.status_code == 200
    assert refresh.json()["provider"] == "manual"
    assert refresh.json()["refreshed"] is False
