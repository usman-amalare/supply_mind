"""Alert lifecycle API, risk sync, isolation, hysteresis, and notifications."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.clock import FrozenClock
from supplymind.core.ids import new_id
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import AlertStatus, AlertType, NotificationEvent, RiskBand
from supplymind.db.session import make_engine, make_session_factory
from supplymind.modules.alerts.models import Alert
from supplymind.modules.alerts.service import AlertService
from supplymind.modules.alerts.thresholds import dedupe_key
from supplymind.modules.catalog.models import Product
from supplymind.modules.identity.models import User
from supplymind.modules.notifications.models import (
    NOTIFICATION_STATUS_PENDING_DELIVERY,
    Notification,
)
from supplymind.modules.risk.models import RiskSnapshot
from supplymind.modules.workspaces.repository import create_owner_workspace
from tests.integration.test_catalog import _create_vendor, _headers
from tests.integration.test_identity import _START, _as, _csrf, _register, make_client


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    with make_client(database_url, clock) as (api, _clock):
        yield api


def _auth(client: TestClient, name: str = "Alert Co") -> dict[str, object]:
    body, cookie = _register(client, name=name)
    _as(client, cookie)
    return body


def _create_product_with_reorder(
    client: TestClient,
    auth: dict[str, object],
    *,
    sku: str,
    stock: str,
    reorder: str,
) -> dict[str, object]:
    response = client.post(
        "/api/v1/products",
        headers=_headers(auth),
        json={
            "sku": sku,
            "name": sku,
            "unit": "bag",
            "reorder_threshold": reorder,
            "current_stock": stock,
            "unit_cost": "1000.00",
            "unit_cost_currency": "NGN",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _seed_sales(client: TestClient, auth: dict[str, object], sku: str, qty: str = "20") -> None:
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


def _enable_recipients(client: TestClient, auth: dict[str, object], email: str) -> None:
    patched = client.patch(
        "/api/v1/workspace/settings",
        headers=_headers(auth),
        json={"notification_prefs": {"recipient_emails": [email], "cooldown_hours": 24}},
    )
    assert patched.status_code == 200, patched.text


def test_risk_recalculate_creates_stockout_and_reorder_alerts(client: TestClient) -> None:
    auth = _auth(client)
    _enable_recipients(client, auth, "owner@example.com")
    vendor = _create_vendor(client, auth, lead=14)
    product = _create_product_with_reorder(client, auth, sku="ALRT-1", stock="5", reorder="50")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, auth, "ALRT-1", qty="10")
    calc = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert calc.status_code == 200, calc.text
    snap = calc.json()["snapshot"]
    assert snap["result_status"] == "ok"
    assert snap["stockout_probability"] is not None
    assert float(snap["stockout_probability"]) >= 0.25

    listed = client.get("/api/v1/alerts", headers=_headers(auth))
    assert listed.status_code == 200
    types = {item["alert_type"] for item in listed.json()["items"]}
    assert "stockout_risk" in types
    assert "reorder_point_reached" in types
    stockout = next(i for i in listed.json()["items"] if i["alert_type"] == "stockout_risk")
    assert stockout["status"] == "open"
    assert stockout["triggering_band"] in {"medium", "high", "critical"}
    assert stockout["severity"] == stockout["triggering_band"]


def test_reused_snapshot_still_syncs_alerts(client: TestClient) -> None:
    auth = _auth(client, name="Reuse Alert")
    vendor = _create_vendor(client, auth, lead=14)
    product = _create_product_with_reorder(client, auth, sku="ALRT-REUSE", stock="5", reorder="1")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, auth, "ALRT-REUSE", qty="10")
    first = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert first.status_code == 200
    assert first.json()["reused_existing"] is False
    second = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert second.status_code == 200
    assert second.json()["reused_existing"] is True
    listed = client.get("/api/v1/alerts", headers=_headers(auth))
    assert listed.json()["total"] >= 1


def test_alerts_are_isolated(client: TestClient) -> None:
    first_body, first_cookie = _register(client, name="IsoA")
    _as(client, first_cookie)
    vendor = _create_vendor(client, first_body, lead=14)
    product = _create_product_with_reorder(client, first_body, sku="ISO-B", stock="5", reorder="50")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(first_body),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, first_body, "ISO-B", qty="10")
    client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(first_body),
    )
    alert_id = client.get("/api/v1/alerts").json()["items"][0]["id"]

    assert client.post(f"/api/v1/alerts/{alert_id}/acknowledge").status_code == 403

    ack = client.post(
        f"/api/v1/alerts/{alert_id}/acknowledge",
        headers=_headers(first_body),
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    second_body, second_cookie = _register(client, name="IsoB")
    _as(client, second_cookie)
    assert client.get("/api/v1/alerts").json()["total"] == 0
    assert client.get(f"/api/v1/alerts/{alert_id}").status_code == 404
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/acknowledge",
            headers={"X-CSRF-Token": _csrf(second_body)},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/resolve",
            headers={"X-CSRF-Token": _csrf(second_body)},
        ).status_code
        == 404
    )

    _as(client, first_cookie)
    resolved = client.post(
        f"/api/v1/alerts/{alert_id}/resolve",
        headers=_headers(first_body),
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"


def test_no_low_band_stockout_via_service(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, product_id = _seed_workspace_product(session)
        snap = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.10"),
            band=RiskBand.LOW,
            reorder=False,
        )
        AlertService(session, TenantContext(workspace_id), clock=clock).sync_from_snapshot(snap)
        session.commit()
        alerts = list(session.scalars(select(Alert).where(Alert.product_id == product_id)))
        assert alerts == []
    engine.dispose()


def test_escalation_hysteresis_and_reopen(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, product_id = _seed_workspace_product(session, email="esc@example.com")
        tenant = TenantContext(workspace_id)
        service = AlertService(session, tenant, clock=clock)

        medium = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.30"),
            band=RiskBand.MEDIUM,
            reorder=False,
        )
        service.sync_from_snapshot(medium)
        session.flush()
        active = session.scalar(
            select(Alert).where(
                Alert.product_id == product_id,
                Alert.alert_type == AlertType.STOCKOUT_RISK,
                Alert.status == AlertStatus.OPEN,
            )
        )
        assert active is not None
        assert active.triggering_band == RiskBand.MEDIUM
        opened_id = active.id

        service.sync_from_snapshot(medium)
        session.flush()
        n_same = session.scalars(
            select(Notification).where(Notification.alert_id == opened_id)
        ).all()
        assert len([n for n in n_same if n.event == NotificationEvent.ESCALATED]) == 0

        high = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.55"),
            band=RiskBand.HIGH,
            reorder=False,
            hash_suffix="high",
        )
        service.sync_from_snapshot(high)
        session.flush()
        session.refresh(active)
        assert active.severity == RiskBand.HIGH
        assert active.triggering_band == RiskBand.MEDIUM
        escalations = list(
            session.scalars(
                select(Notification).where(
                    Notification.alert_id == opened_id,
                    Notification.event == NotificationEvent.ESCALATED,
                )
            )
        )
        assert len(escalations) == 1
        assert escalations[0].event_key == "escalated:medium:high"
        assert escalations[0].status == NOTIFICATION_STATUS_PENDING_DELIVERY

        critical = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.85"),
            band=RiskBand.CRITICAL,
            reorder=False,
            hash_suffix="crit",
        )
        service.sync_from_snapshot(critical)
        session.flush()
        escalations = list(
            session.scalars(
                select(Notification).where(
                    Notification.alert_id == opened_id,
                    Notification.event == NotificationEvent.ESCALATED,
                )
            )
        )
        assert len(escalations) == 2
        keys = {row.event_key for row in escalations}
        assert "escalated:high:critical" in keys

        low = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.20"),
            band=RiskBand.LOW,
            reorder=False,
            hash_suffix="low",
        )
        service.sync_from_snapshot(low)
        session.flush()
        session.refresh(active)
        assert active.status == AlertStatus.AUTO_RESOLVED

        again = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.40"),
            band=RiskBand.MEDIUM,
            reorder=False,
            hash_suffix="again",
        )
        service.sync_from_snapshot(again)
        session.flush()
        open_rows = list(
            session.scalars(
                select(Alert).where(
                    Alert.product_id == product_id,
                    Alert.alert_type == AlertType.STOCKOUT_RISK,
                    Alert.status == AlertStatus.OPEN,
                )
            )
        )
        assert len(open_rows) == 1
        assert open_rows[0].id != opened_id
        session.commit()
    engine.dispose()


def test_null_probability_does_not_open_stockout(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, product_id = _seed_workspace_product(session)
        snap = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=None,
            band=None,
            reorder=True,
            hash_suffix="insuf",
        )
        AlertService(session, TenantContext(workspace_id), clock=clock).sync_from_snapshot(snap)
        session.flush()
        stockout = list(
            session.scalars(
                select(Alert).where(
                    Alert.product_id == product_id,
                    Alert.alert_type == AlertType.STOCKOUT_RISK,
                )
            )
        )
        assert stockout == []
        reorder = list(
            session.scalars(
                select(Alert).where(
                    Alert.product_id == product_id,
                    Alert.alert_type == AlertType.REORDER_POINT_REACHED,
                )
            )
        )
        assert len(reorder) == 1
        session.commit()
    engine.dispose()


def test_opened_cooldown_and_critical_open_bypass(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, product_id = _seed_workspace_product(session, email="cool@example.com")
        service = AlertService(session, TenantContext(workspace_id), clock=clock)
        first = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.30"),
            band=RiskBand.MEDIUM,
            reorder=False,
        )
        service.sync_from_snapshot(first)
        session.flush()
        alert = session.scalar(
            select(Alert).where(
                Alert.product_id == product_id,
                Alert.alert_type == AlertType.STOCKOUT_RISK,
            )
        )
        assert alert is not None
        opened_notes = list(
            session.scalars(
                select(Notification).where(
                    Notification.alert_id == alert.id,
                    Notification.event == NotificationEvent.OPENED,
                )
            )
        )
        assert len(opened_notes) == 1

        # Auto-resolve then reopen at medium: Stage 13 records the second opened
        # notification; send-time cooldown defers SMTP (tested in delivery suite).
        low = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.10"),
            band=RiskBand.LOW,
            reorder=False,
            hash_suffix="r1",
        )
        service.sync_from_snapshot(low)
        session.flush()
        medium_again = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.35"),
            band=RiskBand.MEDIUM,
            reorder=False,
            hash_suffix="r2",
        )
        service.sync_from_snapshot(medium_again)
        session.flush()
        opened_total = list(
            session.scalars(
                select(Notification)
                .join(Alert, Alert.id == Notification.alert_id)
                .where(
                    Notification.workspace_id == workspace_id,
                    Alert.product_id == product_id,
                    Notification.event == NotificationEvent.OPENED,
                )
            )
        )
        assert len(opened_total) == 2

        # Resolve again; open at critical → also recorded (delivery bypasses cooldown)
        low2 = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.05"),
            band=RiskBand.LOW,
            reorder=False,
            hash_suffix="r3",
        )
        service.sync_from_snapshot(low2)
        session.flush()
        critical = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.90"),
            band=RiskBand.CRITICAL,
            reorder=False,
            hash_suffix="r4",
        )
        service.sync_from_snapshot(critical)
        session.flush()
        opened_total = list(
            session.scalars(
                select(Notification)
                .join(Alert, Alert.id == Notification.alert_id)
                .where(
                    Notification.workspace_id == workspace_id,
                    Alert.product_id == product_id,
                    Notification.event == NotificationEvent.OPENED,
                )
            )
        )
        assert len(opened_total) == 3
        session.commit()
    engine.dispose()


def test_idempotent_notification_creation(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, product_id = _seed_workspace_product(session, email="idemp@example.com")
        service = AlertService(session, TenantContext(workspace_id), clock=clock)
        snap = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.30"),
            band=RiskBand.MEDIUM,
            reorder=False,
        )
        service.sync_from_snapshot(snap)
        service.sync_from_snapshot(snap)
        session.flush()
        notes = list(
            session.scalars(select(Notification).where(Notification.workspace_id == workspace_id))
        )
        assert len(notes) == 1
        session.commit()
    engine.dispose()


def test_concurrent_alert_creation_dedupes(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, product_id = _seed_workspace_product(session)
        snap = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.40"),
            band=RiskBand.MEDIUM,
            reorder=False,
        )
        session.commit()
        snap_id = snap.id
        workspace_id_copy = workspace_id
        product_id_copy = product_id

    errors: list[BaseException] = []

    def worker() -> None:
        try:
            with factory() as session:
                row = session.get(RiskSnapshot, snap_id)
                assert row is not None
                AlertService(
                    session, TenantContext(workspace_id_copy), clock=clock
                ).sync_from_snapshot(row)
                session.commit()
        except BaseException as exc:  # noqa: BLE001 — collect for assertion
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []

    with factory() as session:
        rows = list(
            session.scalars(
                select(Alert).where(
                    Alert.product_id == product_id_copy,
                    Alert.alert_type == AlertType.STOCKOUT_RISK,
                    Alert.status.in_((AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED)),
                )
            )
        )
        assert len(rows) == 1
        assert rows[0].dedupe_key == dedupe_key(product_id_copy, AlertType.STOCKOUT_RISK.value)
    engine.dispose()


def test_risk_recalculation_resolves_eligible_alerts(
    client: TestClient,
    database_url: str,
    clock: FrozenClock,
) -> None:
    # Drive lifecycle via service with controlled probabilities after an API open path.
    auth = _auth(client, name="Resolve Path")
    vendor = _create_vendor(client, auth, lead=14)
    product = _create_product_with_reorder(client, auth, sku="ALRT-RES", stock="5", reorder="50")
    client.put(
        f"/api/v1/products/{product['id']}/vendors/primary",
        headers=_headers(auth),
        json={"vendor_id": vendor["id"]},
    )
    _seed_sales(client, auth, "ALRT-RES", qty="10")
    calc = client.post(
        f"/api/v1/products/{product['id']}/risk/recalculate",
        headers=_headers(auth),
    )
    assert calc.status_code == 200
    workspace = auth["workspace"]
    assert isinstance(workspace, dict)
    workspace_id = UUID(str(workspace["id"]))
    product_id = UUID(str(product["id"]))

    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        active = session.scalar(
            select(Alert).where(
                Alert.workspace_id == workspace_id,
                Alert.product_id == product_id,
                Alert.alert_type == AlertType.STOCKOUT_RISK,
                Alert.status == AlertStatus.OPEN,
            )
        )
        assert active is not None
        low = _snapshot(
            session,
            workspace_id,
            product_id,
            probability=Decimal("0.01"),
            band=RiskBand.LOW,
            reorder=False,
            hash_suffix="resolve",
        )
        AlertService(session, TenantContext(workspace_id), clock=clock).sync_from_snapshot(low)
        session.commit()
        session.refresh(active)
        assert active.status == AlertStatus.AUTO_RESOLVED
    engine.dispose()


def _seed_workspace_product(session: Session, *, email: str | None = None) -> tuple[UUID, UUID]:
    user = User(
        id=new_id(),
        email=email or f"user-{new_id()}@example.com",
        password_hash="x" * 60,
        is_active=True,
    )
    session.add(user)
    session.flush()
    workspace, _membership, settings = create_owner_workspace(
        session, user_id=user.id, name="Alert WS"
    )
    if email:
        settings.notification_prefs = {
            "recipient_emails": [email],
            "cooldown_hours": 24,
        }
    product = Product(
        id=new_id(),
        workspace_id=workspace.id,
        sku=f"S-{new_id().hex[:8]}",
        name="P",
        unit="each",
        current_stock=Decimal("10"),
        reorder_threshold=Decimal("5"),
    )
    session.add(product)
    session.flush()
    return workspace.id, product.id


def _snapshot(
    session: Session,
    workspace_id: UUID,
    product_id: UUID,
    *,
    probability: Decimal | None,
    band: RiskBand | None,
    reorder: bool,
    hash_suffix: str = "a",
) -> RiskSnapshot:
    row = RiskSnapshot(
        id=new_id(),
        workspace_id=workspace_id,
        product_id=product_id,
        computed_at=FrozenClock(_START).now(),
        inputs_hash=(hash_suffix + "0" * 64)[:64],
        engine_version="test",
        stockout_probability=probability,
        risk_band=band,
        evidence={"reorder_point_reached": reorder, "result_status": "ok"},
        contributions={},
        data_quality={},
    )
    session.add(row)
    session.flush()
    return row
