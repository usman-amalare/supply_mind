"""Sales CSV import, commit, coverage, and isolation tests."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from supplymind.clock import FrozenClock
from supplymind.db.enums import StockReason
from supplymind.modules.inventory.models import StockAdjustment
from supplymind.modules.sales.models import SalesDaily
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


def _auth(client: TestClient, name: str = "Sales Co") -> dict[str, object]:
    body, cookie = _register(client, name=name)
    _as(client, cookie)
    return body


def _csv_bytes(text: str) -> bytes:
    return text.encode("utf-8")


def _upload(
    client: TestClient,
    auth: dict[str, object],
    content: str,
    *,
    filename: str = "sales.csv",
    content_type: str = "text/csv",
    duplicate_policy: str = "skip",
    deduct_from_stock: str = "false",
) -> object:
    return client.post(
        "/api/v1/sales-imports",
        headers=_headers(auth),
        files={"file": (filename, BytesIO(_csv_bytes(content)), content_type)},
        data={
            "date_format": "iso",
            "duplicate_policy": duplicate_policy,
            "deduct_from_stock": deduct_from_stock,
        },
    )


def test_sales_import_preview_commit_and_coverage(
    client: TestClient,
    database_url: str,
) -> None:
    auth = _auth(client)
    vendor = _create_vendor(client, auth)
    product = _create_product(client, auth, sku="RICE-50", stock="100")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )

    content = (
        "sku,sale_date,quantity\n"
        "RICE-50,2026-01-01,3\n"
        "RICE-50,2026-01-02,2.5\n"
        "MISSING,2026-01-01,1\n"
        "RICE-50,2026-01-01,9\n"
        "RICE-50,bad-date,1\n"
    )
    uploaded = _upload(client, auth, content)
    assert uploaded.status_code == 201, uploaded.text
    body = uploaded.json()
    assert body["status"] == "previewed"
    assert body["row_count"] == 5
    assert body["valid_row_count"] == 2
    assert body["error_row_count"] == 3
    import_id = body["id"]

    rows = client.get(f"/api/v1/sales-imports/{import_id}/rows")
    assert rows.status_code == 200
    assert rows.json()["total"] == 5
    statuses = {item["row_number"]: item["status"] for item in rows.json()["items"]}
    assert statuses[2] == "valid"
    assert statuses[3] == "valid"
    assert statuses[4] == "unknown_sku"
    assert statuses[5] == "duplicate"
    assert statuses[6] == "error"

    committed = client.post(
        f"/api/v1/sales-imports/{import_id}/commit",
        headers=_headers(auth),
    )
    assert committed.status_code == 200, committed.text
    assert committed.json()["committed_rows"] == 2
    assert committed.json()["status"] == "committed"

    again = client.post(
        f"/api/v1/sales-imports/{import_id}/commit",
        headers=_headers(auth),
    )
    assert again.status_code == 200
    assert again.json()["status"] == "committed"

    daily = client.get(f"/api/v1/products/{product['id']}/sales-daily")
    assert daily.status_code == 200
    assert daily.json()["total"] == 2
    coverage = client.get(f"/api/v1/products/{product['id']}/sales-coverage")
    assert coverage.status_code == 200
    assert coverage.json()["covered_from"] == "2026-01-01"
    assert coverage.json()["covered_to"] == "2026-01-02"

    with db_session(database_url) as session:
        stored = list(
            session.scalars(
                select(SalesDaily).where(SalesDaily.product_id == UUID(str(product["id"])))
            )
        )
        assert len(stored) == 2


def test_sales_replace_deduct_reverses_prior_and_applies_new(
    client: TestClient,
    database_url: str,
) -> None:
    auth = _auth(client, name="Replace Co")
    vendor = _create_vendor(client, auth)
    product = _create_product(client, auth, sku="SOAP-1", stock="30")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )

    first = _upload(
        client,
        auth,
        "sku,sale_date,quantity\nSOAP-1,2026-07-01,10\n",
        deduct_from_stock="true",
    )
    assert first.status_code == 201
    assert (
        client.post(
            f"/api/v1/sales-imports/{first.json()['id']}/commit",
            headers=_headers(auth),
        ).status_code
        == 200
    )
    assert client.get(f"/api/v1/products/{product['id']}").json()["current_stock"] == "20.000"

    second = _upload(
        client,
        auth,
        "sku,sale_date,quantity\nSOAP-1,2026-07-01,4\n",
        duplicate_policy="replace",
        deduct_from_stock="true",
    )
    assert second.status_code == 201
    result = client.post(
        f"/api/v1/sales-imports/{second.json()['id']}/commit",
        headers=_headers(auth),
    )
    assert result.status_code == 200
    assert result.json()["replaced_rows"] == 1
    assert result.json()["stock_adjustments"] == 2
    # +10 correction then -4 deduction => stock 20+10-4 = 26
    assert client.get(f"/api/v1/products/{product['id']}").json()["current_stock"] == "26.000"

    # Idempotent re-commit must not change stock again.
    again = client.post(
        f"/api/v1/sales-imports/{second.json()['id']}/commit",
        headers=_headers(auth),
    )
    assert again.status_code == 200
    assert client.get(f"/api/v1/products/{product['id']}").json()["current_stock"] == "26.000"

    with db_session(database_url) as session:
        rows = list(
            session.scalars(
                select(StockAdjustment).where(
                    StockAdjustment.product_id == UUID(str(product["id"]))
                )
            )
        )
        # initial + first deduction + reverse correction + new deduction
        # created_at can tie within one transaction; assert by multiset, not index order.
        assert len(rows) == 4
        pairs = {(row.reason, row.delta) for row in rows}
        assert pairs == {
            (StockReason.INITIAL, Decimal("30.000")),
            (StockReason.SALE_DEDUCTION, Decimal("-10.000")),
            (StockReason.CORRECTION, Decimal("10.000")),
            (StockReason.SALE_DEDUCTION, Decimal("-4.000")),
        }
        sale = session.scalar(
            select(SalesDaily).where(SalesDaily.product_id == UUID(str(product["id"])))
        )
        assert sale is not None
        assert sale.quantity == Decimal("4.000")


def test_sales_import_skip_duplicate_and_optional_stock_deduction(
    client: TestClient,
    database_url: str,
) -> None:
    auth = _auth(client, name="Deduct Co")
    vendor = _create_vendor(client, auth)
    product = _create_product(client, auth, sku="OIL-1", stock="20")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )

    first = _upload(client, auth, "sku,sale_date,quantity\nOIL-1,2026-02-01,4\n")
    assert first.status_code == 201
    assert (
        client.post(
            f"/api/v1/sales-imports/{first.json()['id']}/commit",
            headers=_headers(auth),
        ).status_code
        == 200
    )

    second = _upload(
        client,
        auth,
        "sku,sale_date,quantity\nOIL-1,2026-02-01,9\nOIL-1,2026-02-02,5\n",
        duplicate_policy="skip",
        deduct_from_stock="true",
    )
    assert second.status_code == 201
    result = client.post(
        f"/api/v1/sales-imports/{second.json()['id']}/commit",
        headers=_headers(auth),
    )
    assert result.status_code == 200
    assert result.json()["committed_rows"] == 1
    assert result.json()["skipped_duplicates"] == 1
    assert result.json()["stock_adjustments"] == 1

    product_after = client.get(f"/api/v1/products/{product['id']}")
    assert product_after.json()["current_stock"] == "15.000"

    with db_session(database_url) as session:
        adjustments = list(
            session.scalars(
                select(StockAdjustment).where(
                    StockAdjustment.product_id == UUID(str(product["id"])),
                    StockAdjustment.reason == StockReason.SALE_DEDUCTION,
                )
            )
        )
        assert len(adjustments) == 1
        assert adjustments[0].delta == Decimal("-5.000")


def test_sales_import_rejects_duplicate_file_hash(client: TestClient) -> None:
    auth = _auth(client, name="Hash Co")
    _create_product(client, auth, sku="A-1", stock="1")
    content = "sku,sale_date,quantity\nA-1,2026-03-01,1\n"
    first = _upload(client, auth, content)
    assert first.status_code == 201
    second = _upload(client, auth, content)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "duplicate_import_file"


def test_sales_routes_are_isolated(client: TestClient) -> None:
    first_auth = _auth(client, name="Alpha")
    product = _create_product(client, first_auth, sku="X-1", stock="3")
    uploaded = _upload(
        client,
        first_auth,
        "sku,sale_date,quantity\nX-1,2026-04-01,1\n",
    )
    assert uploaded.status_code == 201
    import_id = uploaded.json()["id"]
    first_workspace = first_auth["workspace"]
    assert isinstance(first_workspace, dict)

    second, second_cookie = _register(client, name="Beta")
    _as(client, second_cookie)
    assert client.get(f"/api/v1/sales-imports/{import_id}").status_code == 404
    assert (
        client.post(
            f"/api/v1/sales-imports/{import_id}/commit",
            headers={"X-CSRF-Token": _csrf(second)},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/products/{product['id']}/sales-daily").status_code == 404
    listed = client.get(
        "/api/v1/sales-imports",
        params={"workspace_id": first_workspace["id"]},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 0


def test_sales_upload_requires_csrf_and_auth(client: TestClient) -> None:
    auth = _auth(client, name="Sec Co")
    content = "sku,sale_date,quantity\nZ-1,2026-05-01,1\n"
    missing = client.post(
        "/api/v1/sales-imports",
        files={"file": ("sales.csv", BytesIO(_csv_bytes(content)), "text/csv")},
        data={"date_format": "iso", "duplicate_policy": "skip", "deduct_from_stock": "false"},
    )
    assert missing.status_code == 403
    client.cookies.clear()
    assert (
        client.post(
            "/api/v1/sales-imports",
            headers=_headers(auth),
            files={"file": ("sales.csv", BytesIO(_csv_bytes(content)), "text/csv")},
            data={
                "date_format": "iso",
                "duplicate_policy": "skip",
                "deduct_from_stock": "false",
            },
        ).status_code
        == 401
    )


def test_sales_list_query_cannot_switch_tenant(client: TestClient) -> None:
    auth = _auth(client, name="Form Co")
    _create_product(client, auth, sku="F-1", stock="1")
    response = _upload(client, auth, "sku,sale_date,quantity\nF-1,2026-06-01,1\n")
    assert response.status_code == 201
    foreign = client.get(
        "/api/v1/sales-imports",
        params={"workspace_id": str(uuid4())},
    )
    assert foreign.status_code == 200
    assert foreign.json()["total"] == 1
