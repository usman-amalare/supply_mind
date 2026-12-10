"""Explanation API, isolation, caching, and unconfigured fallback."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from supplymind.clock import FrozenClock
from supplymind.core.ids import new_id
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import ExplanationSource, RiskBand
from supplymind.db.session import make_engine, make_session_factory
from supplymind.modules.explanations.models import AiUsage, Explanation
from supplymind.modules.explanations.service import ExplanationService
from supplymind.modules.explanations.usage import UsageGate
from supplymind.modules.jobs.models import Job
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


def _auth(client: TestClient, name: str = "Explain Co") -> dict[str, object]:
    body, cookie = _register(client, name=name)
    _as(client, cookie)
    return body


def _seed_sales(client: TestClient, auth: dict[str, object], sku: str, qty: str = "5") -> None:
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


def _product_with_risk(client: TestClient, auth: dict[str, object], sku: str) -> dict[str, object]:
    vendor = _create_vendor(client, auth, lead=7)
    product = _create_product(client, auth, sku=sku, stock="20")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, auth, sku, qty="3")
    calc = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert calc.status_code == 200, calc.text
    return product


def test_generate_uses_fallback_when_unconfigured(client: TestClient) -> None:
    auth = _auth(client)
    product = _product_with_risk(client, auth, "EXP-1")
    assert client.post(f"/api/v1/products/{product['id']}/explanation/generate").status_code == 403
    generated = client.post(
        f"/api/v1/products/{product['id']}/explanation/generate",
        headers=_headers(auth),
    )
    assert generated.status_code == 200, generated.text
    body = generated.json()
    assert body["status"] == "ready"
    assert body["explanation"]["source"] == "fallback"
    assert body["explanation"]["provider"] == "deterministic"
    assert body["job_id"] is None

    again = client.post(
        f"/api/v1/products/{product['id']}/explanation/generate",
        headers=_headers(auth),
    )
    assert again.status_code == 200
    assert again.json()["explanation"]["id"] == body["explanation"]["id"]

    fetched = client.get(f"/api/v1/products/{product['id']}/explanation")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["explanation"]["id"]


def test_explanations_are_isolated(client: TestClient) -> None:
    first = _auth(client, name="Alpha Exp")
    product = _product_with_risk(client, first, "EXP-ISO")
    generated = client.post(
        f"/api/v1/products/{product['id']}/explanation/generate",
        headers=_headers(first),
    )
    assert generated.status_code == 200
    snapshot_id = generated.json()["explanation"]["snapshot_id"]
    explanation_path = f"/api/v1/products/{product['id']}/explanation"

    second, cookie = _register(client, name="Beta Exp")
    _as(client, cookie)
    assert client.get(explanation_path).status_code == 404
    assert (
        client.post(
            explanation_path + "/generate",
            headers={"X-CSRF-Token": _csrf(second)},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/risk-snapshots/{snapshot_id}/explanation").status_code == 404
    assert (
        client.post(
            f"/api/v1/risk-snapshots/{snapshot_id}/explanation/generate",
            headers={"X-CSRF-Token": _csrf(second)},
        ).status_code
        == 404
    )


def test_usage_cap_blocks_and_records(
    database_url: str,
    clock: FrozenClock,
) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    settings = build_settings(
        database_url=database_url,
        openai_api_key="test-key",
        openai_model="configured-by-env",
        openai_price_input_per_m=Decimal("1"),
        openai_price_output_per_m=Decimal("2"),
        ai_monthly_token_cap=10,
        ai_monthly_cost_cap=Decimal("1"),
    )
    with factory() as session:
        from supplymind.modules.catalog.models import Product
        from supplymind.modules.identity.models import User
        from supplymind.modules.workspaces.repository import create_owner_workspace

        user = User(
            id=new_id(),
            email=f"cap-{new_id()}@example.com",
            password_hash="x" * 60,
        )
        session.add(user)
        session.flush()
        workspace, _m, ws_settings = create_owner_workspace(session, user_id=user.id, name="Cap WS")
        ws_settings.ai_monthly_token_cap = 10
        ws_settings.ai_monthly_cost_cap = Decimal("1")
        product = Product(
            id=new_id(),
            workspace_id=workspace.id,
            sku=f"C-{new_id().hex[:6]}",
            name="P",
            unit="each",
            current_stock=Decimal("10"),
            reorder_threshold=Decimal("5"),
        )
        session.add(product)
        session.flush()
        snap = RiskSnapshot(
            id=new_id(),
            workspace_id=workspace.id,
            product_id=product.id,
            computed_at=clock.now(),
            inputs_hash="b" * 64,
            engine_version="test",
            stockout_probability=Decimal("0.40"),
            risk_band=RiskBand.MEDIUM,
            evidence={
                "result_status": "ok",
                "flags": [],
                "demand_mean": 2,
                "available_stock": "10",
            },
            contributions={
                "method": "exact_shapley",
                "stock_position": 0.4,
                "shares_presented": False,
                "quantifiable_factors": [],
                "excluded": [],
                "factor_evidence": {},
            },
            data_quality={},
        )
        session.add(snap)
        session.commit()
        tenant = TenantContext(workspace.id)
        gate = UsageGate(session, tenant, clock=clock, settings=settings)
        assert gate.live_ai_allowed() is True
        gate.record_success(
            prompt_tokens=8,
            completion_tokens=8,
            estimated_cost=Decimal("0.5"),
        )
        session.commit()
        assert gate.would_exceed(prompt_tokens=5, completion_tokens=5) is True
        service = ExplanationService(session, tenant, clock=clock, settings=settings)
        row = service.generate_now(snap.id)
        session.commit()
        assert row.source == ExplanationSource.FALLBACK
        usage = session.scalar(select(AiUsage).where(AiUsage.workspace_id == workspace.id))
        assert usage is not None
        assert usage.blocked_requests >= 1
    engine.dispose()


def test_explanation_job_with_fallback(
    client: TestClient,
    database_url: str,
    clock: FrozenClock,
) -> None:
    # Unconfigured OpenAI: generate persists fallback without job.
    auth = _auth(client, name="Job Exp")
    product = _product_with_risk(client, auth, "EXP-JOB")
    client.post(
        f"/api/v1/products/{product['id']}/explanation/generate",
        headers=_headers(auth),
    )
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        rows = list(session.scalars(select(Explanation)))
        assert any(row.source == ExplanationSource.FALLBACK for row in rows)
        jobs = list(session.scalars(select(Job).where(Job.job_type == "explanation.generate")))
        # Unconfigured path must not enqueue failing OpenAI jobs.
        assert jobs == []
    engine.dispose()
