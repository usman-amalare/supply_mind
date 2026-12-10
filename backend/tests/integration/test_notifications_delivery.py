"""Stage 13 notification delivery, cooldown, verification, and password-reset mail."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.clock import FrozenClock
from supplymind.core.ids import new_id
from supplymind.core.security import hash_token
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import AlertStatus, AlertType, NotificationEvent, RiskBand
from supplymind.db.session import make_engine, make_session_factory
from supplymind.modules.alerts.models import Alert
from supplymind.modules.catalog.models import Product
from supplymind.modules.identity.models import User
from supplymind.modules.identity.service import IdentityService
from supplymind.modules.notifications.delivery import NotificationDeliveryService
from supplymind.modules.notifications.models import (
    NOTIFICATION_STATUS_DEFERRED,
    NOTIFICATION_STATUS_FAILED,
    NOTIFICATION_STATUS_PENDING_DELIVERY,
    NOTIFICATION_STATUS_SENDING,
    NOTIFICATION_STATUS_SENT,
    Notification,
    NotificationRecipient,
)
from supplymind.modules.notifications.provider import (
    EmailDeliveryError,
    OutboundEmail,
    SendResult,
)
from supplymind.modules.notifications.repository import NotificationRepository
from supplymind.modules.notifications.verification import RecipientVerificationService
from supplymind.modules.risk.models import RiskSnapshot
from supplymind.modules.workspaces.repository import create_owner_workspace
from tests.integration.test_identity import _START, _as, _csrf, _register, make_client
from tests.support import build_settings


class MemoryProvider:
    def __init__(self, *, fail_with: EmailDeliveryError | None = None) -> None:
        self.sent: list[OutboundEmail] = []
        self.fail_with = fail_with
        self.calls = 0

    async def send(self, message: OutboundEmail) -> SendResult:
        self.calls += 1
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append(message)
        return SendResult(provider_message_id=f"mem-{self.calls}")


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def client(database_url: str, clock: FrozenClock) -> Iterator[TestClient]:
    with make_client(database_url, clock) as (api, _clock):
        yield api


def _settings(**overrides: object):
    data = {
        "smtp_enabled": True,
        "smtp_host": "localhost",
        "smtp_port": 1025,
        "smtp_from": "supplymind@localhost",
        "smtp_tls_mode": "none",
        "frontend_origins": "http://localhost:5173",
        "job_retry_base_seconds": 10,
        "job_retry_max_seconds": 100,
    }
    data.update(overrides)
    return build_settings(**data)


def _seed(
    session: Session,
    *,
    email: str = "ops@example.com",
    verified: bool = True,
) -> tuple[UUID, UUID, UUID, Notification]:
    user = User(
        id=new_id(),
        email=f"owner-{new_id().hex[:8]}@example.com",
        password_hash="x" * 60,
        is_active=True,
    )
    session.add(user)
    session.flush()
    workspace, _m, settings = create_owner_workspace(session, user_id=user.id, name="Notify WS")
    settings.notification_prefs = {"recipient_emails": [email], "cooldown_hours": 24}
    product = Product(
        id=new_id(),
        workspace_id=workspace.id,
        sku=f"N-{new_id().hex[:8]}",
        name="Widget",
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
        computed_at=_START,
        inputs_hash=("n" + "0" * 63)[:64],
        engine_version="test",
        stockout_probability=Decimal("0.40"),
        risk_band=RiskBand.HIGH,
        evidence={"reorder_point_reached": False, "result_status": "ok"},
        contributions={},
        data_quality={},
    )
    session.add(snap)
    session.flush()
    alert = Alert(
        id=new_id(),
        workspace_id=workspace.id,
        product_id=product.id,
        alert_type=AlertType.STOCKOUT_RISK,
        severity=RiskBand.HIGH,
        triggering_band=RiskBand.HIGH,
        status=AlertStatus.OPEN,
        opened_at=_START,
        snapshot_id=snap.id,
        dedupe_key=f"{product.id}:stockout_risk",
    )
    session.add(alert)
    session.flush()
    note = Notification(
        id=new_id(),
        workspace_id=workspace.id,
        alert_id=alert.id,
        event=NotificationEvent.OPENED,
        event_key="opened",
        recipient=email,
        status=NOTIFICATION_STATUS_PENDING_DELIVERY,
        attempts=0,
    )
    session.add(note)
    if verified:
        session.add(
            NotificationRecipient(
                id=new_id(),
                workspace_id=workspace.id,
                email=email,
                verified_at=_START,
            )
        )
    else:
        session.add(
            NotificationRecipient(
                id=new_id(),
                workspace_id=workspace.id,
                email=email,
                verified_at=None,
            )
        )
    session.commit()
    return workspace.id, product.id, alert.id, note


def test_successful_delivery_and_idempotent_resend(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, _product_id, _alert_id, note = _seed(session)
        service = NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        )
        service.deliver(note.id)
        session.refresh(note)
        assert note.status == NOTIFICATION_STATUS_SENT
        assert note.provider_message_id == "mem-1"
        assert len(provider.sent) == 1
        service.deliver(note.id)
        assert len(provider.sent) == 1
    engine.dispose()


def test_unverified_recipient_is_deferred(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, _p, _a, note = _seed(session, verified=False)
        NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        ).deliver(note.id)
        session.refresh(note)
        assert note.status == NOTIFICATION_STATUS_DEFERRED
        assert note.last_error == "recipient_unverified"
        assert provider.calls == 0
    engine.dispose()


def test_disabled_smtp_defers_without_provider_call(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, _p, _a, note = _seed(session)
        NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(smtp_enabled=False),
            provider=provider,
        ).deliver(note.id)
        session.refresh(note)
        assert note.status == NOTIFICATION_STATUS_DEFERRED
        assert note.last_error == "smtp_disabled"
        assert provider.calls == 0
    engine.dispose()


def test_permanent_smtp_failure(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider(fail_with=EmailDeliveryError("smtp_auth_failed", transient=False))
    with factory() as session:
        workspace_id, _p, _a, note = _seed(session)
        NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        ).deliver(note.id)
        session.refresh(note)
        assert note.status == NOTIFICATION_STATUS_FAILED
        assert note.last_error == "smtp_auth_failed"
    engine.dispose()


def test_transient_failure_defers_with_backoff(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider(fail_with=EmailDeliveryError("smtp_timeout", transient=True))
    with factory() as session:
        workspace_id, _p, _a, note = _seed(session)
        NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        ).deliver(note.id)
        session.refresh(note)
        assert note.status == NOTIFICATION_STATUS_DEFERRED
        assert note.attempts == 1
        assert note.next_attempt_at is not None
    engine.dispose()


def test_abandoned_sending_recovers(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, _p, _a, note = _seed(session)
        note.status = NOTIFICATION_STATUS_SENDING
        note.updated_at = clock.now() - timedelta(seconds=400)
        session.commit()
        NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        ).deliver(note.id)
        session.refresh(note)
        assert note.status == NOTIFICATION_STATUS_SENT
        assert provider.calls == 1
    engine.dispose()


def test_cooldown_across_alerts_same_product(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, product_id, alert_id, first = _seed(session, email="cool@example.com")
        service = NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        )
        service.deliver(first.id)
        session.refresh(first)
        assert first.status == NOTIFICATION_STATUS_SENT

        snap2 = RiskSnapshot(
            id=new_id(),
            workspace_id=workspace_id,
            product_id=product_id,
            computed_at=_START,
            inputs_hash=("q" + "0" * 63)[:64],
            engine_version="test",
            stockout_probability=Decimal("0.35"),
            risk_band=RiskBand.MEDIUM,
            evidence={"reorder_point_reached": False, "result_status": "ok"},
            contributions={},
            data_quality={},
        )
        session.add(snap2)
        session.flush()
        alert2 = Alert(
            id=new_id(),
            workspace_id=workspace_id,
            product_id=product_id,
            alert_type=AlertType.REORDER_POINT_REACHED,
            severity=RiskBand.MEDIUM,
            triggering_band=RiskBand.MEDIUM,
            status=AlertStatus.OPEN,
            opened_at=_START,
            snapshot_id=snap2.id,
            dedupe_key=f"{product_id}:reorder_point_reached",
        )
        session.add(alert2)
        session.flush()
        second = Notification(
            id=new_id(),
            workspace_id=workspace_id,
            alert_id=alert2.id,
            event=NotificationEvent.OPENED,
            event_key="opened",
            recipient="cool@example.com",
            status=NOTIFICATION_STATUS_PENDING_DELIVERY,
            attempts=0,
        )
        session.add(second)
        session.commit()
        service.deliver(second.id)
        session.refresh(second)
        assert second.status == NOTIFICATION_STATUS_DEFERRED
        assert second.last_error == "cooldown_active"
        assert len(provider.sent) == 1
        del alert_id
    engine.dispose()


def test_critical_escalation_bypasses_cooldown(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, product_id, _a, first = _seed(session, email="crit@example.com")
        service = NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        )
        service.deliver(first.id)
        alert = session.get(Alert, first.alert_id)
        assert alert is not None
        alert.severity = RiskBand.CRITICAL
        esc = Notification(
            id=new_id(),
            workspace_id=workspace_id,
            alert_id=alert.id,
            event=NotificationEvent.ESCALATED,
            event_key="escalated:high:critical",
            recipient="crit@example.com",
            status=NOTIFICATION_STATUS_PENDING_DELIVERY,
            attempts=0,
        )
        session.add(esc)
        session.commit()
        service.deliver(esc.id)
        session.refresh(esc)
        assert esc.status == NOTIFICATION_STATUS_SENT
        assert len(provider.sent) == 2
        del product_id
    engine.dispose()


def test_different_products_not_blocked_by_cooldown(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, _p1, _a1, first = _seed(session, email="multi@example.com")
        service = NotificationDeliveryService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            provider=provider,
        )
        service.deliver(first.id)
        product2 = Product(
            id=new_id(),
            workspace_id=workspace_id,
            sku=f"N2-{new_id().hex[:8]}",
            name="Other",
            unit="each",
            current_stock=Decimal("3"),
            reorder_threshold=Decimal("5"),
        )
        session.add(product2)
        session.flush()
        snap = RiskSnapshot(
            id=new_id(),
            workspace_id=workspace_id,
            product_id=product2.id,
            computed_at=_START,
            inputs_hash=("r" + "0" * 63)[:64],
            engine_version="test",
            stockout_probability=Decimal("0.50"),
            risk_band=RiskBand.HIGH,
            evidence={"reorder_point_reached": False, "result_status": "ok"},
            contributions={},
            data_quality={},
        )
        session.add(snap)
        session.flush()
        alert2 = Alert(
            id=new_id(),
            workspace_id=workspace_id,
            product_id=product2.id,
            alert_type=AlertType.STOCKOUT_RISK,
            severity=RiskBand.HIGH,
            triggering_band=RiskBand.HIGH,
            status=AlertStatus.OPEN,
            opened_at=_START,
            snapshot_id=snap.id,
            dedupe_key=f"{product2.id}:stockout_risk",
        )
        session.add(alert2)
        session.flush()
        second = Notification(
            id=new_id(),
            workspace_id=workspace_id,
            alert_id=alert2.id,
            event=NotificationEvent.OPENED,
            event_key="opened",
            recipient="multi@example.com",
            status=NOTIFICATION_STATUS_PENDING_DELIVERY,
            attempts=0,
        )
        session.add(second)
        session.commit()
        service.deliver(second.id)
        session.refresh(second)
        assert second.status == NOTIFICATION_STATUS_SENT
        assert len(provider.sent) == 2
    engine.dispose()


def test_concurrent_delivery_respects_cooldown(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    provider = MemoryProvider()
    with factory() as session:
        workspace_id, product_id, _a, first = _seed(session, email="race@example.com")
        snap = RiskSnapshot(
            id=new_id(),
            workspace_id=workspace_id,
            product_id=product_id,
            computed_at=_START,
            inputs_hash=("s" + "0" * 63)[:64],
            engine_version="test",
            stockout_probability=Decimal("0.33"),
            risk_band=RiskBand.MEDIUM,
            evidence={"reorder_point_reached": True, "result_status": "ok"},
            contributions={},
            data_quality={},
        )
        session.add(snap)
        session.flush()
        alert2 = Alert(
            id=new_id(),
            workspace_id=workspace_id,
            product_id=product_id,
            alert_type=AlertType.REORDER_POINT_REACHED,
            severity=RiskBand.MEDIUM,
            triggering_band=RiskBand.MEDIUM,
            status=AlertStatus.OPEN,
            opened_at=_START,
            snapshot_id=snap.id,
            dedupe_key=f"{product_id}:reorder_point_reached",
        )
        session.add(alert2)
        session.flush()
        second = Notification(
            id=new_id(),
            workspace_id=workspace_id,
            alert_id=alert2.id,
            event=NotificationEvent.OPENED,
            event_key="opened",
            recipient="race@example.com",
            status=NOTIFICATION_STATUS_PENDING_DELIVERY,
            attempts=0,
        )
        session.add(second)
        session.commit()
        first_id, second_id = first.id, second.id

    barriers = threading.Barrier(2)
    errors: list[BaseException] = []

    def _run(notification_id: UUID) -> None:
        try:
            with factory() as session:
                barriers.wait(timeout=5)
                NotificationDeliveryService(
                    session,
                    TenantContext(workspace_id),
                    clock=clock,
                    settings=_settings(),
                    provider=provider,
                ).deliver(notification_id)
        except BaseException as exc:  # noqa: BLE001 — gather for assertion
            errors.append(exc)

    t1 = threading.Thread(target=_run, args=(first_id,))
    t2 = threading.Thread(target=_run, args=(second_id,))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)
    assert not errors

    with factory() as session:
        rows = list(
            session.scalars(select(Notification).where(Notification.id.in_((first_id, second_id))))
        )
        statuses = {row.status for row in rows}
        assert NOTIFICATION_STATUS_SENT in statuses
        assert statuses <= {
            NOTIFICATION_STATUS_SENT,
            NOTIFICATION_STATUS_DEFERRED,
        }
        assert len(provider.sent) == 1
    engine.dispose()


def test_verification_flow_and_cross_workspace(
    database_url: str, clock: FrozenClock, client: TestClient
) -> None:
    body_a, cookie_a = _register(client, name="Verify A")
    _as(client, cookie_a)
    email = "alerts@example.com"
    patch = client.patch(
        "/api/v1/workspace/settings",
        headers={"X-CSRF-Token": _csrf(body_a)},
        json={"notification_prefs": {"recipient_emails": [email], "cooldown_hours": 24}},
    )
    assert patch.status_code == 200, patch.text

    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    workspace_a = UUID(str(body_a["workspace"]["id"]))
    with factory() as session:
        service = RecipientVerificationService(
            session,
            TenantContext(workspace_a),
            clock=clock,
            settings=_settings(),
            actor_id=UUID(str(body_a["user"]["id"])),
            provider=MemoryProvider(),
        )
        service.request_verification(email)
        row = NotificationRepository(session, TenantContext(workspace_a)).get_recipient(email)
        assert row is not None
        assert row.verified_at is None
        assert row.verification_token_hash is not None
        # Recover raw token by issuing a known token for confirm path.
        raw = "test-verification-token-value-001"
        row.verification_token_hash = hash_token(raw)
        row.token_expires_at = clock.now() + timedelta(hours=1)
        session.commit()

    confirm = client.post(
        "/api/v1/workspace/notification-recipients/verifications",
        headers={"X-CSRF-Token": _csrf(body_a)},
        json={"email": email, "token": raw},
    )
    assert confirm.status_code == 204

    body_b, cookie_b = _register(client, name="Verify B", email="owner-b@example.com")
    _as(client, cookie_b)
    # Cross-workspace: B cannot confirm A's address even with A's token.
    foreign = client.post(
        "/api/v1/workspace/notification-recipients/verifications",
        headers={"X-CSRF-Token": _csrf(body_b)},
        json={"email": email, "token": raw},
    )
    assert foreign.status_code == 400
    del body_b
    engine.dispose()


def test_replaced_email_invalidates_verification(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, _p, _a, _n = _seed(session, email="old@example.com", verified=True)
        repo = NotificationRepository(session, TenantContext(workspace_id))
        assert repo.get_recipient("old@example.com") is not None
        repo.sync_emails(["new@example.com"])
        session.commit()
        assert repo.get_recipient("old@example.com") is None
        fresh = repo.get_recipient("new@example.com")
        assert fresh is not None
        assert fresh.verified_at is None
    engine.dispose()


def test_expired_verification_token_rejected(database_url: str, clock: FrozenClock) -> None:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        workspace_id, _p, _a, _n = _seed(session, email="exp@example.com", verified=False)
        row = NotificationRepository(session, TenantContext(workspace_id)).get_recipient(
            "exp@example.com"
        )
        assert row is not None
        raw = "expired-token-value-abcdefgh"
        row.verification_token_hash = hash_token(raw)
        row.token_expires_at = clock.now() - timedelta(minutes=1)
        session.commit()
        service = RecipientVerificationService(
            session,
            TenantContext(workspace_id),
            clock=clock,
            settings=_settings(),
            actor_id=new_id(),
            provider=MemoryProvider(),
        )
        from supplymind.core.errors import AppError

        with pytest.raises(AppError) as caught:
            service.confirm_verification(email="exp@example.com", token=raw)
        assert caught.value.code == "invalid_verification_token"
    engine.dispose()


def test_password_reset_email_delivery_and_privacy(
    database_url: str, clock: FrozenClock, client: TestClient
) -> None:
    body, cookie = _register(client, name="Reset Co", email="reset-user@example.com")
    _as(client, cookie)
    provider = MemoryProvider()
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        prepared = IdentityService(session, clock, _settings()).prepare_password_reset(
            email="reset-user@example.com", request_id="r1"
        )
        assert prepared is not None
        email, raw = prepared
        from supplymind.modules.notifications.mailer import send_password_reset_email

        assert send_password_reset_email(
            settings=_settings(), to_address=email, raw_token=raw, provider=provider
        )
        assert len(provider.sent) == 1
        assert raw not in provider.sent[0].subject
        # Body may include token when no frontend URL — ensure we at least delivered.
        assert (
            "Password reset" in provider.sent[0].subject
            or "reset" in provider.sent[0].subject.lower()
        )

    response = client.post(
        "/api/v1/auth/password-resets",
        json={"email": "reset-user@example.com"},
    )
    assert response.status_code == 204
    assert "token" not in response.text.lower()
    del body
    engine.dispose()


def test_notification_recipient_verification_is_isolated(
    database_url: str, clock: FrozenClock, client: TestClient
) -> None:
    body_a, cookie_a = _register(client, name="Iso A")
    _as(client, cookie_a)
    email = "iso@example.com"
    client.patch(
        "/api/v1/workspace/settings",
        headers={"X-CSRF-Token": _csrf(body_a)},
        json={"notification_prefs": {"recipient_emails": [email], "cooldown_hours": 24}},
    )
    req = client.post(
        "/api/v1/workspace/notification-recipients/verification-requests",
        headers={"X-CSRF-Token": _csrf(body_a)},
        json={"email": email},
    )
    assert req.status_code == 204

    body_b, cookie_b = _register(client, name="Iso B", email="iso-owner-b@example.com")
    _as(client, cookie_b)
    denied = client.post(
        "/api/v1/workspace/notification-recipients/verification-requests",
        headers={"X-CSRF-Token": _csrf(body_b)},
        json={"email": email},
    )
    assert denied.status_code == 404
    del body_a, body_b, cookie_a, cookie_b
