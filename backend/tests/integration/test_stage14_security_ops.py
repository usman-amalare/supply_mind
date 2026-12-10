"""Stage 14: rate limits, audit/usage APIs, duration logs, ops visibility."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from supplymind.clock import FrozenClock
from supplymind.core.ids import new_id
from supplymind.core.logging import configure_logging
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import JobStatus, RiskBand
from supplymind.db.session import make_engine, make_session_factory
from supplymind.main import create_app
from supplymind.modules.audit.models import AuditLog
from supplymind.modules.explanations.service import ExplanationService
from supplymind.modules.explanations.usage import UsageGate
from supplymind.modules.jobs.models import Job
from supplymind.modules.jobs.service import JobService
from supplymind.modules.notifications.models import (
    NOTIFICATION_STATUS_DEFERRED,
    NOTIFICATION_STATUS_FAILED,
    NOTIFICATION_STATUS_PENDING_DELIVERY,
    Notification,
)
from supplymind.modules.risk.models import RiskSnapshot
from tests.integration.test_catalog import _create_product, _create_vendor, _headers
from tests.integration.test_identity import _START, _as, _csrf, _register
from tests.support import build_settings


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    settings = build_settings(
        database_url=database_url,
        explanation_rate_limit_attempts=3,
        explanation_rate_limit_window_seconds=600,
    )
    app = create_app(settings, clock=clock)
    with TestClient(app) as api:
        yield api


def _auth(client: TestClient, name: str = "Stage14 Co") -> dict[str, object]:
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


def test_explanation_generate_rate_limit_and_retry_after(
    client: TestClient,
    database_url: str,
) -> None:
    auth = _auth(client)
    product = _product_with_risk(client, auth, "S14-RL")
    path = f"/api/v1/products/{product['id']}/explanation/generate"
    headers = _headers(auth)

    for _ in range(3):
        ok = client.post(path, headers=headers)
        assert ok.status_code == 200, ok.text

    blocked = client.post(path, headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert "Retry-After" in blocked.headers
    assert int(blocked.headers["Retry-After"]) >= 1

    assert client.post(path).status_code == 403

    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        jobs = list(session.scalars(select(Job).where(Job.job_type == "explanation.generate")))
        assert jobs == []
    engine.dispose()


def test_snapshot_explanation_generate_is_rate_limited(client: TestClient) -> None:
    auth = _auth(client, name="Snap RL")
    product = _product_with_risk(client, auth, "S14-SNAP")
    first = client.post(
        f"/api/v1/products/{product['id']}/explanation/generate",
        headers=_headers(auth),
    )
    assert first.status_code == 200
    snapshot_id = first.json()["explanation"]["snapshot_id"]
    path = f"/api/v1/risk-snapshots/{snapshot_id}/explanation/generate"
    # Shared limiter bucket: already used one attempt via product route.
    client.post(path, headers=_headers(auth))
    client.post(path, headers=_headers(auth))
    blocked = client.post(path, headers=_headers(auth))
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


def test_ai_cap_blocked_writes_audit(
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
            email=f"cap-audit-{new_id()}@example.com",
            password_hash="x" * 60,
        )
        session.add(user)
        session.flush()
        workspace, _m, ws_settings = create_owner_workspace(
            session, user_id=user.id, name="Cap Audit"
        )
        ws_settings.ai_monthly_token_cap = 10
        ws_settings.ai_monthly_cost_cap = Decimal("1")
        product = Product(
            id=new_id(),
            workspace_id=workspace.id,
            sku=f"CA-{new_id().hex[:6]}",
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
            inputs_hash="c" * 64,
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
        gate = UsageGate(
            session,
            tenant,
            clock=clock,
            settings=settings,
            actor_id=user.id,
            request_id="req-cap-1",
        )
        gate.record_success(
            prompt_tokens=8,
            completion_tokens=8,
            estimated_cost=Decimal("0.5"),
        )
        session.commit()
        service = ExplanationService(
            session,
            tenant,
            clock=clock,
            settings=settings,
            actor_id=user.id,
            request_id="req-cap-1",
        )
        service.generate_now(snap.id)
        session.commit()
        events = list(
            session.scalars(
                select(AuditLog).where(
                    AuditLog.workspace_id == workspace.id,
                    AuditLog.action == "ai_cap_blocked",
                )
            )
        )
        assert len(events) == 1
        event = events[0]
        assert event.actor == str(user.id)
        assert event.request_id == "req-cap-1"
        assert event.after is not None
        assert event.after["period"] == clock.now().date().replace(day=1).isoformat()
        blob = json.dumps(event.after)
        assert "test-key" not in blob
        assert "prompt" not in blob.lower() or "prompt_tokens" not in blob
    engine.dispose()


def test_fx_manual_is_audited(client: TestClient, database_url: str) -> None:
    auth = _auth(client, name="FX Audit")
    headers = _headers(auth)
    create = client.post(
        "/api/v1/fx/manual",
        headers=headers,
        json={
            "rate": "1400.50",
            "observed_on": "2026-12-09",
            "rate_type": "official_nfem",
            "note": "seed",
        },
    )
    assert create.status_code == 200, create.text
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        rows = list(
            session.scalars(
                select(AuditLog).where(
                    AuditLog.action.in_(("fx_manual_created", "fx_manual_updated"))
                )
            )
        )
        assert len(rows) >= 1
        row = rows[-1]
        assert row.workspace_id == UUID(str(auth["workspace"]["id"]))
        assert row.actor == str(auth["user"]["id"])
        assert row.after is not None
        assert "rate" in row.after
        assert "password" not in json.dumps(row.after).lower()
        refresh = client.post("/api/v1/fx/refresh", headers=headers)
        assert refresh.status_code == 200
        assert refresh.json()["refreshed"] is False
        # Manual provider refresh is read-only — no refresh audit event required.
        refresh_audits = list(
            session.scalars(select(AuditLog).where(AuditLog.action.like("fx_refresh_%")))
        )
        assert refresh_audits == []
    engine.dispose()


def test_audit_logs_and_ai_usage_are_isolated(client: TestClient) -> None:
    first = _auth(client, name="Audit A")
    product = _product_with_risk(client, first, "AUD-A")
    client.post(
        f"/api/v1/products/{product['id']}/explanation/generate",
        headers=_headers(first),
    )
    listed = client.get("/api/v1/audit-logs", headers=_headers(first))
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert body["page"] == 1
    assert body["page_size"] <= 100
    assert body["total"] >= 1
    ids = [item["id"] for item in body["items"]]
    assert len(ids) == len(set(ids))

    page2 = client.get("/api/v1/audit-logs?page=1&page_size=1", headers=_headers(first))
    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 1

    filtered = client.get(
        "/api/v1/audit-logs?action=explanation_created",
        headers=_headers(first),
    )
    assert filtered.status_code == 200
    assert all(item["action"] == "explanation_created" for item in filtered.json()["items"])

    usage = client.get("/api/v1/ai-usage", headers=_headers(first))
    assert usage.status_code == 200
    usage_body = usage.json()
    assert "period_start" in usage_body
    assert "blocked_requests" in usage_body
    assert "token_cap" in usage_body
    assert usage_body["live_ai_allowed"] is False

    second, cookie = _register(client, name="Audit B")
    _as(client, cookie)
    other = client.get("/api/v1/audit-logs", headers={"X-CSRF-Token": _csrf(second)})
    assert other.status_code == 200
    other_ids = {item["id"] for item in other.json()["items"]}
    assert set(ids).isdisjoint(other_ids)

    other_usage = client.get("/api/v1/ai-usage")
    assert other_usage.status_code == 200
    # Cross-workspace query param must not switch tenant.
    spoof = client.get(f"/api/v1/audit-logs?workspace_id={auth_workspace(first)}")
    assert spoof.status_code == 200
    spoof_ids = {item["id"] for item in spoof.json()["items"]}
    assert set(ids).isdisjoint(spoof_ids)


def auth_workspace(auth: dict[str, object]) -> str:
    return str(auth["workspace"]["id"])


def test_request_duration_logging(
    database_url: str,
    clock: FrozenClock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO")
    settings = build_settings(database_url=database_url)
    app = create_app(settings, clock=clock)
    with TestClient(app) as client:
        ok = client.get("/health?token=secret-should-not-log")
        assert ok.status_code == 200
        missing = client.get("/api/v1/workspace")
        assert missing.status_code == 401
    captured = capsys.readouterr().err
    access_lines = [
        line for line in captured.splitlines() if '"logger": "supplymind.access"' in line
    ]
    assert access_lines
    access_blob = "\n".join(access_lines)
    by_path = {json.loads(line)["http_path"]: json.loads(line) for line in access_lines}
    health = by_path["/health"]
    assert health["duration_ms"] >= 0
    assert health["http_status"] == 200
    assert health["request_id"]
    assert "token=secret" not in access_blob
    assert "?" not in health["http_path"]
    assert "authorization" not in access_blob.lower()
    denied = by_path["/api/v1/workspace"]
    assert denied["duration_ms"] >= 0
    assert denied["http_status"] == 401


def test_ops_jobs_summary_aggregates(database_url: str, clock: FrozenClock) -> None:
    token = "ops-secret-token-value-32chars!!"
    settings = build_settings(database_url=database_url, ops_token=token)
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        from supplymind.db.enums import AlertStatus, AlertType, NotificationEvent
        from supplymind.modules.alerts.models import Alert
        from supplymind.modules.catalog.models import Product
        from supplymind.modules.identity.models import User
        from supplymind.modules.workspaces.repository import create_owner_workspace

        user = User(
            id=new_id(),
            email=f"ops-{new_id()}@example.com",
            password_hash="x" * 60,
        )
        session.add(user)
        session.flush()
        workspace, _m, _s = create_owner_workspace(session, user_id=user.id, name="Ops WS")
        product = Product(
            id=new_id(),
            workspace_id=workspace.id,
            sku=f"OPS-{new_id().hex[:6]}",
            name="Ops Product",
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
            inputs_hash="d" * 64,
            engine_version="test",
            stockout_probability=Decimal("0.50"),
            risk_band=RiskBand.HIGH,
            evidence={"result_status": "ok", "flags": []},
            contributions={
                "method": "exact_shapley",
                "stock_position": 0.5,
                "shares_presented": False,
                "quantifiable_factors": [],
                "excluded": [],
                "factor_evidence": {},
            },
            data_quality={},
        )
        session.add(snap)
        session.flush()
        alert = Alert(
            id=new_id(),
            workspace_id=workspace.id,
            product_id=product.id,
            snapshot_id=snap.id,
            alert_type=AlertType.STOCKOUT_RISK,
            status=AlertStatus.OPEN,
            severity=RiskBand.HIGH,
            triggering_band=RiskBand.HIGH,
            dedupe_key=f"ops-{new_id().hex[:8]}",
            opened_at=clock.now(),
        )
        session.add(alert)
        session.flush()
        JobService(session, clock=clock, settings=settings).enqueue(
            job_type="system.ping",
            payload={},
        )
        session.add(
            Job(
                id=new_id(),
                workspace_id=workspace.id,
                job_type="explanation.generate",
                payload={"snapshot_id": str(snap.id)},
                run_at=clock.now(),
                status=JobStatus.FAILED,
                attempts=5,
                max_attempts=5,
                priority=100,
            )
        )
        session.add(
            Notification(
                id=new_id(),
                workspace_id=workspace.id,
                alert_id=alert.id,
                event=NotificationEvent.OPENED,
                event_key="opened:ops",
                recipient="ops@example.com",
                status=NOTIFICATION_STATUS_PENDING_DELIVERY,
            )
        )
        session.add(
            Notification(
                id=new_id(),
                workspace_id=workspace.id,
                alert_id=alert.id,
                event=NotificationEvent.ESCALATED,
                event_key="escalated:ops",
                recipient="ops@example.com",
                status=NOTIFICATION_STATUS_DEFERRED,
                last_error="cooldown_active",
            )
        )
        session.add(
            Notification(
                id=new_id(),
                workspace_id=workspace.id,
                alert_id=alert.id,
                event=NotificationEvent.OPENED,
                event_key="opened:ops-fail",
                recipient="ops@example.com",
                status=NOTIFICATION_STATUS_FAILED,
                last_error="smtp_timeout",
            )
        )
        session.commit()

        summary = JobService(session, clock=clock, settings=settings).summary()
        assert summary["counts"]["failed"] >= 1
        assert summary["retry_exhausted"] >= 1
        assert any(
            row["job_type"] == "explanation.generate" for row in summary["failed_by_job_type"]
        )
        assert summary["notifications"]["pending_delivery"] >= 1
        assert summary["notifications"]["deferred"] >= 1
        assert summary["notifications"]["failed"] >= 1
        assert summary["smtp_related_failures"] >= 1
        assert any(row["reason"] == "cooldown_active" for row in summary["deferred_reasons"])
        assert "ops@example.com" not in json.dumps(summary)
    engine.dispose()

    app = create_app(settings, clock=clock)
    with TestClient(app) as client:
        # OPS_TOKEN configured → missing token is 401, not 404.
        assert client.get("/ops/jobs").status_code == 401
        unauthorized = client.get("/ops/jobs", headers={"X-Ops-Token": "wrong"})
        assert unauthorized.status_code == 401
        ok = client.get("/ops/jobs", headers={"X-Ops-Token": token})
        assert ok.status_code == 200, ok.text
        body = ok.json()
        assert "by_job_type" in body
        assert "notifications" in body
        dumped = json.dumps(body)
        assert "ops@example.com" not in dumped
        assert "password" not in dumped.lower()
