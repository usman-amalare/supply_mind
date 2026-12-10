"""Order create/receipt/cancel and vendor delivery-performance tests."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from supplymind.clock import FrozenClock
from supplymind.db.enums import StockReason
from supplymind.modules.inventory.models import StockAdjustment
from tests.integration.test_catalog import _create_product, _create_vendor, _headers
from tests.integration.test_identity import (
    _START,
    _as,
    _csrf,
    _register,
    db_session,
    make_client,
)


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    with make_client(database_url, clock) as (api, _clock):
        yield api


def _auth(client: TestClient, name: str = "Orders Co") -> dict[str, object]:
    body, cookie = _register(client, name=name)
    _as(client, cookie)
    return body


def test_order_create_partial_receipt_complete_and_performance(
    client: TestClient,
    database_url: str,
) -> None:
    auth = _auth(client)
    vendor = _create_vendor(client, auth, lead=5)
    product = _create_product(client, auth, sku="BAG-1", stock="10")

    created = client.post(
        "/api/v1/orders",
        headers=_headers(auth),
        json={
            "vendor_id": vendor["id"],
            "order_date": "2026-01-01",
            "expected_date": "2026-01-08",
            "lines": [{"product_id": product["id"], "qty_ordered": "10"}],
        },
    )
    assert created.status_code == 201, created.text
    order = created.json()
    assert order["status"] == "open"
    assert order["lines"][0]["qty_outstanding"] == "10.000"
    order_id = order["id"]

    partial = client.post(
        f"/api/v1/orders/{order_id}/receipts",
        headers=_headers(auth),
        json={"lines": [{"product_id": product["id"], "qty": "4"}]},
    )
    assert partial.status_code == 200, partial.text
    assert partial.json()["status"] == "open"
    assert partial.json()["lines"][0]["qty_received"] == "4.000"
    assert partial.json()["lines"][0]["qty_outstanding"] == "6.000"
    assert client.get(f"/api/v1/products/{product['id']}").json()["current_stock"] == "14.000"

    done = client.post(
        f"/api/v1/orders/{order_id}/receipts",
        headers=_headers(auth),
        json={
            "lines": [{"product_id": product["id"], "qty": "6"}],
            "actual_delivery_date": "2026-01-10",
            "complete": True,
        },
    )
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "delivered"
    assert done.json()["actual_delivery_date"] == "2026-01-10"
    assert done.json()["is_late"] is True
    assert client.get(f"/api/v1/products/{product['id']}").json()["current_stock"] == "20.000"

    performance = client.get(f"/api/v1/vendors/{vendor['id']}/delivery-performance")
    assert performance.status_code == 200
    body = performance.json()
    assert body["delivered_order_count"] == 1
    assert body["late_count"] == 1
    assert body["evidence_status"] == "insufficient"
    assert body["observations"][0]["lateness_days"] == 2
    assert body["observations"][0]["lead_time_days"] == 9

    with db_session(database_url) as session:
        receipts = list(
            session.scalars(
                select(StockAdjustment).where(
                    StockAdjustment.product_id == UUID(str(product["id"])),
                    StockAdjustment.reason == StockReason.RECEIPT,
                )
            )
        )
        assert len(receipts) == 2
        assert sum((row.delta for row in receipts), Decimal("0")) == Decimal("10.000")


def test_delivery_performance_sufficient_after_five_deliveries(
    client: TestClient,
) -> None:
    auth = _auth(client, name="Perf Co")
    vendor = _create_vendor(client, auth, lead=3)
    product = _create_product(client, auth, sku="PERF-1", stock="0")
    for index in range(5):
        day = f"2026-05-0{index + 1}"
        expected = f"2026-05-{index + 3:02d}"
        actual = expected if index < 4 else f"2026-05-{index + 4:02d}"
        created = client.post(
            "/api/v1/orders",
            headers=_headers(auth),
            json={
                "vendor_id": vendor["id"],
                "order_date": day,
                "expected_date": expected,
                "lines": [{"product_id": product["id"], "qty_ordered": "1"}],
            },
        )
        assert created.status_code == 201, created.text
        received = client.post(
            f"/api/v1/orders/{created.json()['id']}/receipts",
            headers=_headers(auth),
            json={
                "lines": [{"product_id": product["id"], "qty": "1"}],
                "actual_delivery_date": actual,
                "complete": True,
            },
        )
        assert received.status_code == 200, received.text

    performance = client.get(f"/api/v1/vendors/{vendor['id']}/delivery-performance")
    assert performance.status_code == 200
    body = performance.json()
    assert body["delivered_order_count"] == 5
    assert body["on_time_count"] == 4
    assert body["late_count"] == 1
    assert body["evidence_status"] == "sufficient"
    assert body["on_time_rate"] == "0.8000"
    assert len(body["observations"]) == 5


def test_order_cancel_and_over_receipt_rejected(client: TestClient) -> None:
    auth = _auth(client, name="Cancel Co")
    vendor = _create_vendor(client, auth)
    product = _create_product(client, auth, sku="CAN-1", stock="1")
    created = client.post(
        "/api/v1/orders",
        headers=_headers(auth),
        json={
            "vendor_id": vendor["id"],
            "order_date": "2026-02-01",
            "expected_date": "2026-02-05",
            "lines": [{"product_id": product["id"], "qty_ordered": "3"}],
        },
    )
    order_id = created.json()["id"]
    over = client.post(
        f"/api/v1/orders/{order_id}/receipts",
        headers=_headers(auth),
        json={"lines": [{"product_id": product["id"], "qty": "4"}]},
    )
    assert over.status_code == 409
    assert over.json()["error"]["code"] == "receipt_exceeds_ordered"

    cancelled = client.post(f"/api/v1/orders/{order_id}/cancel", headers=_headers(auth))
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_orders_are_isolated(client: TestClient) -> None:
    first = _auth(client, name="Alpha")
    vendor = _create_vendor(client, first)
    product = _create_product(client, first, sku="ISO-1", stock="2")
    created = client.post(
        "/api/v1/orders",
        headers=_headers(first),
        json={
            "vendor_id": vendor["id"],
            "order_date": "2026-03-01",
            "expected_date": "2026-03-04",
            "lines": [{"product_id": product["id"], "qty_ordered": "2"}],
        },
    )
    assert created.status_code == 201
    order_id = created.json()["id"]

    second, second_cookie = _register(client, name="Beta")
    _as(client, second_cookie)
    assert client.get(f"/api/v1/orders/{order_id}").status_code == 404
    assert (
        client.post(
            f"/api/v1/orders/{order_id}/receipts",
            headers={"X-CSRF-Token": _csrf(second)},
            json={"lines": [{"product_id": product["id"], "qty": "1"}]},
        ).status_code
        == 404
    )
    listed = client.get(
        "/api/v1/orders",
        params={"workspace_id": str(uuid4())},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 0
    assert client.get(f"/api/v1/vendors/{vendor['id']}/delivery-performance").status_code == 404


def test_order_csrf_required(client: TestClient) -> None:
    auth = _auth(client, name="Csrf Co")
    vendor = _create_vendor(client, auth)
    product = _create_product(client, auth, sku="CSRF-1", stock="1")
    missing = client.post(
        "/api/v1/orders",
        json={
            "vendor_id": vendor["id"],
            "order_date": "2026-04-01",
            "expected_date": "2026-04-02",
            "lines": [{"product_id": product["id"], "qty_ordered": "1"}],
        },
    )
    assert missing.status_code == 403
