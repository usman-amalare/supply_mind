"""Risk API, snapshot persistence, jobs, and tenant isolation."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from supplymind.clock import FrozenClock
from supplymind.db.enums import JobStatus
from supplymind.db.session import make_engine, make_session_factory
from supplymind.modules.jobs.models import Job
from supplymind.modules.jobs.worker import Worker
from supplymind.modules.risk.models import RiskSnapshot
from tests.integration.test_catalog import _create_product, _create_vendor, _headers
from tests.integration.test_identity import _START, _as, _csrf, _register, make_client
from tests.support import build_settings


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    with make_client(database_url, clock) as (api, _clock):
        yield api


def _auth(client: TestClient, name: str = "Risk Co") -> dict[str, object]:
    body, cookie = _register(client, name=name)
    _as(client, cookie)
    return body


def _seed_sales(client: TestClient, auth: dict[str, object], sku: str, qty: str = "5") -> None:
    # 56 days of sales ending at frozen clock date (2026-10-29).
    start = date(2026, 10, 29)
    lines = ["sku,sale_date,quantity"]
    for offset in range(56):
        day = start - timedelta(days=offset)
        lines.append(f"{sku},{day.isoformat()},{qty}")
    content = ("\n".join(lines) + "\n").encode("utf-8")
    upload = client.post(
        "/api/v1/sales-imports",
        headers=_headers(auth),
        files={"file": ("sales.csv", content, "text/csv")},
        data={"deduct_from_stock": "false"},
    )
    assert upload.status_code == 201, upload.text
    commit = client.post(
        f"/api/v1/sales-imports/{upload.json()['id']}/commit",
        headers=_headers(auth),
    )
    assert commit.status_code == 200, commit.text


def test_recalculate_persists_and_reuses_hash(client: TestClient) -> None:
    auth = _auth(client)
    vendor = _create_vendor(client, auth, lead=7)
    product = _create_product(client, auth, sku="RISK-1", stock="100")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, auth, "RISK-1", qty="2")

    first = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["reused_existing"] is False
    assert body["snapshot"]["result_status"] == "ok"
    assert body["snapshot"]["stockout_probability"] is not None

    second = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert second.status_code == 200
    assert second.json()["reused_existing"] is True
    assert second.json()["snapshot"]["id"] == body["snapshot"]["id"]

    latest = client.get(f"/api/v1/products/{product['id']}/risk")
    assert latest.status_code == 200
    assert latest.json()["id"] == body["snapshot"]["id"]

    history = client.get(f"/api/v1/products/{product['id']}/risk/history")
    assert history.status_code == 200
    assert history.json()["total"] == 1


def test_stock_adjustment_enqueues_risk_job(
    client: TestClient,
    database_url: str,
    clock: FrozenClock,
) -> None:
    auth = _auth(client, name="Adj Risk")
    vendor = _create_vendor(client, auth)
    product = _create_product(client, auth, sku="ADJ-R", stock="50")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    adj = client.post(
        f"/api/v1/products/{product['id']}/stock-adjustments",
        headers=_headers(auth),
        json={"delta": "5", "reason": "manual_count"},
    )
    assert adj.status_code == 201, adj.text

    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        jobs = list(session.scalars(select(Job).where(Job.job_type == "risk.recalculate_product")))
        assert any(
            job.status == JobStatus.PENDING
            and str(product["id"]) in str(job.payload.get("product_id"))
            for job in jobs
        )
    settings = build_settings(database_url=database_url, job_batch_size=20)
    Worker(
        factory, settings, clock=clock, worker_id="risk-w", stop_when_idle=True, max_cycles=5
    ).run()
    with factory() as session:
        snaps = list(session.scalars(select(RiskSnapshot)))
        assert any(str(row.product_id) == str(product["id"]) for row in snaps)
    engine.dispose()


def test_risk_routes_are_isolated(client: TestClient) -> None:
    first = _auth(client, name="Alpha Risk")
    vendor = _create_vendor(client, first)
    product = _create_product(client, first, sku="ISO-R", stock="20")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(first),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, first, "ISO-R", qty="1")
    calc = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(first),
    )
    assert calc.status_code == 200

    second, cookie = _register(client, name="Beta Risk")
    _as(client, cookie)
    assert client.get(f"/api/v1/products/{product['id']}/risk").status_code == 404
    assert (
        client.post(
            f"/api/v1/products/{product['id']}/risk/recalculate",
            headers={"X-CSRF-Token": _csrf(second)},
        ).status_code
        == 404
    )
    listed = client.get("/api/v1/risk-snapshots")
    assert listed.status_code == 200
    assert listed.json()["total"] == 0
