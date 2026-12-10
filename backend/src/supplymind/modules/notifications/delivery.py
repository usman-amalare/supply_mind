"""Notification delivery: claim, cooldown, SMTP send, retries.

SMTP cannot guarantee exactly-once delivery if the process crashes after the
provider accepts a message but before the row is marked ``sent``. Recovery
prefers not re-sending completed rows; abandoned ``sending`` may re-attempt.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import AlertType, NotificationEvent, RiskBand
from supplymind.modules.alerts.models import Alert
from supplymind.modules.catalog.models import Product
from supplymind.modules.jobs.backoff import retry_delay
from supplymind.modules.jobs.errors import PermanentJobError
from supplymind.modules.jobs.service import JobService
from supplymind.modules.notifications import templates
from supplymind.modules.notifications.models import (
    NOTIFICATION_STATUS_DEFERRED,
    NOTIFICATION_STATUS_FAILED,
    NOTIFICATION_STATUS_PENDING_DELIVERY,
    NOTIFICATION_STATUS_SENDING,
    NOTIFICATION_STATUS_SENT,
    Notification,
)
from supplymind.modules.notifications.provider import (
    EmailDeliveryDisabledError,
    EmailDeliveryError,
    EmailProvider,
    OutboundEmail,
)
from supplymind.modules.notifications.repository import NotificationRepository
from supplymind.modules.notifications.smtp import build_email_provider
from supplymind.modules.risk.models import RiskSnapshot
from supplymind.modules.workspaces.models import Workspace, WorkspaceSettings

_logger = logging.getLogger("supplymind.notifications.delivery")

_MAX_DELIVERY_ATTEMPTS = 5
_SENDING_STALE_SECONDS = 300


class NotificationDeliveryService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        settings: Settings,
        provider: EmailProvider | None = None,
        request_id: str | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = NotificationRepository(session, tenant)
        self._clock = clock
        self._settings = settings
        self._provider = provider if provider is not None else build_email_provider(settings)
        self._request_id = request_id

    def deliver(self, notification_id: UUID) -> None:
        row = self._repo.get_for_update(notification_id)
        if row is None:
            raise PermanentJobError("notification_not_found")
        if row.status == NOTIFICATION_STATUS_SENT:
            return
        if row.status == NOTIFICATION_STATUS_FAILED:
            return
        now = self._clock.now()
        if row.status == NOTIFICATION_STATUS_SENDING:
            stale_before = now - timedelta(seconds=_SENDING_STALE_SECONDS)
            if row.updated_at > stale_before:
                # Another worker may still be sending; exit without failing the job.
                return
            row.status = NOTIFICATION_STATUS_PENDING_DELIVERY
            row.last_error = "sending_abandoned_recovered"
            self._session.flush()

        if row.status not in (
            NOTIFICATION_STATUS_PENDING_DELIVERY,
            NOTIFICATION_STATUS_DEFERRED,
        ):
            raise PermanentJobError("notification_not_deliverable")

        if row.next_attempt_at is not None and row.next_attempt_at > now:
            self._requeue(row.id, run_at=row.next_attempt_at)
            return

        alert = self._session.scalar(
            select(Alert).where(
                Alert.workspace_id == self._tenant.workspace_id,
                Alert.id == row.alert_id,
            )
        )
        if alert is None:
            row.status = NOTIFICATION_STATUS_FAILED
            row.last_error = "alert_missing"
            self._session.commit()
            return

        self._repo.lock_product_delivery(alert.product_id)
        # Re-read after lock in case of concurrent updates.
        row = self._repo.get_for_update(notification_id)
        if row is None or row.status == NOTIFICATION_STATUS_SENT:
            return
        assert row is not None

        prefs = self._cooldown_hours()
        bypass = _bypasses_cooldown(row, alert)
        if not bypass:
            prior = self._repo.product_sent_within(alert.product_id, now=now, cooldown_hours=prefs)
            if prior is not None and prior.id != row.id:
                defer_until = prior.updated_at + timedelta(hours=prefs)
                if defer_until <= now:
                    defer_until = now + timedelta(hours=prefs)
                row.status = NOTIFICATION_STATUS_DEFERRED
                row.last_error = "cooldown_active"
                row.next_attempt_at = defer_until
                self._session.commit()
                self._requeue(row.id, run_at=defer_until)
                return

        recipient = self._repo.get_recipient(row.recipient)
        if recipient is None or recipient.verified_at is None:
            row.status = NOTIFICATION_STATUS_DEFERRED
            row.last_error = "recipient_unverified"
            row.next_attempt_at = now + timedelta(hours=1)
            self._session.commit()
            self._requeue(row.id, run_at=row.next_attempt_at)
            return

        if not self._settings.smtp_delivery_configured():
            row.status = NOTIFICATION_STATUS_DEFERRED
            row.last_error = "smtp_disabled"
            row.next_attempt_at = now + timedelta(minutes=15)
            self._session.commit()
            self._requeue(row.id, run_at=row.next_attempt_at)
            return

        row.status = NOTIFICATION_STATUS_SENDING
        row.updated_at = now
        row.last_error = None
        self._session.flush()

        message = self._build_message(row, alert)
        try:
            result = asyncio.run(self._provider.send(message))
        except EmailDeliveryDisabledError:
            row.status = NOTIFICATION_STATUS_DEFERRED
            row.last_error = "smtp_disabled"
            row.next_attempt_at = now + timedelta(minutes=15)
            self._session.commit()
            self._requeue(row.id, run_at=row.next_attempt_at)
            return
        except EmailDeliveryError as exc:
            row.attempts = int(row.attempts) + 1
            row.last_error = exc.code
            if not exc.transient or row.attempts >= _MAX_DELIVERY_ATTEMPTS:
                row.status = NOTIFICATION_STATUS_FAILED
                row.next_attempt_at = None
                self._session.commit()
                return
            delay = retry_delay(
                attempts=row.attempts,
                base_seconds=self._settings.job_retry_base_seconds,
                max_seconds=self._settings.job_retry_max_seconds,
            )
            row.status = NOTIFICATION_STATUS_DEFERRED
            row.next_attempt_at = now + delay
            self._session.commit()
            self._requeue(row.id, run_at=row.next_attempt_at)
            return

        row.status = NOTIFICATION_STATUS_SENT
        row.attempts = int(row.attempts) + 1
        row.provider_message_id = result.provider_message_id
        row.last_error = None
        row.next_attempt_at = None
        row.updated_at = self._clock.now()
        self._session.commit()
        _logger.info(
            "notification sent notification_id=%s alert_id=%s",
            row.id,
            row.alert_id,
        )

    def enqueue_after_commit(self, notification_ids: list[UUID]) -> None:
        for notification_id in notification_ids:
            self._enqueue(notification_id, run_at=self._clock.now(), reschedule=False)

    def _enqueue(
        self,
        notification_id: UUID,
        *,
        run_at: datetime,
        reschedule: bool,
    ) -> None:
        jobs = JobService(self._session, clock=self._clock, settings=self._settings)
        # Initial enqueue uses a stable dedupe key. Deferred reschedules must use a
        # distinct key because the current job is still RUNNING when we schedule.
        if reschedule:
            dedupe = (
                f"{self._tenant.workspace_id}:notification:deliver:"
                f"{notification_id}:{run_at.isoformat()}"
            )
        else:
            dedupe = f"{self._tenant.workspace_id}:notification:deliver:{notification_id}"
        try:
            jobs.enqueue(
                job_type="notification.deliver",
                payload={"notification_id": str(notification_id)},
                workspace_id=self._tenant.workspace_id,
                dedupe_key=dedupe,
                run_at=run_at,
                request_id=self._request_id,
            )
        except AppError as exc:
            if exc.code == "duplicate_job":
                return
            _logger.warning(
                "notification enqueue failed code=%s notification_id=%s",
                exc.code,
                notification_id,
            )
            self._session.rollback()
        except Exception:
            _logger.exception("notification enqueue failed notification_id=%s", notification_id)
            self._session.rollback()

    def _requeue(self, notification_id: UUID, *, run_at: datetime) -> None:
        self._enqueue(notification_id, run_at=run_at, reschedule=True)

    def _cooldown_hours(self) -> int:
        settings = self._session.scalar(
            select(WorkspaceSettings).where(
                WorkspaceSettings.workspace_id == self._tenant.workspace_id
            )
        )
        if settings is None or not isinstance(settings.notification_prefs, dict):
            return 24
        raw = settings.notification_prefs.get("cooldown_hours", 24)
        return raw if isinstance(raw, int) else 24

    def _build_message(self, row: Notification, alert: Alert) -> OutboundEmail:
        workspace = self._session.scalar(
            select(Workspace).where(Workspace.id == self._tenant.workspace_id)
        )
        product = self._session.scalar(
            select(Product).where(
                Product.workspace_id == self._tenant.workspace_id,
                Product.id == alert.product_id,
            )
        )
        snapshot = self._session.scalar(
            select(RiskSnapshot).where(
                RiskSnapshot.workspace_id == self._tenant.workspace_id,
                RiskSnapshot.id == alert.snapshot_id,
            )
        )
        workspace_name = workspace.name if workspace is not None else "workspace"
        product_label = product.sku if product is not None else f"product:{alert.product_id}"
        probability = None
        if snapshot is not None and snapshot.stockout_probability is not None:
            probability = format(snapshot.stockout_probability, "f")
        app_url = self._settings.public_app_base_url()
        severity = alert.severity.value
        rendered = _select_template(
            row,
            alert,
            workspace_name=workspace_name,
            product_label=product_label,
            severity=severity,
            probability=probability,
            app_url=app_url,
        )
        assert self._settings.smtp_from is not None
        return OutboundEmail(
            to_address=row.recipient,
            subject=rendered.subject,
            text_body=rendered.text_body,
            html_body=rendered.html_body,
            from_address=self._settings.smtp_from,
            from_name=self._settings.smtp_from_name,
        )


def enqueue_notification_deliveries(
    session: Session,
    tenant: TenantContext,
    notification_ids: list[UUID],
    *,
    clock: Clock,
    settings: Settings,
    request_id: str | None = None,
) -> None:
    if not notification_ids:
        return
    NotificationDeliveryService(
        session,
        tenant,
        clock=clock,
        settings=settings,
        request_id=request_id,
    ).enqueue_after_commit(notification_ids)


def _bypasses_cooldown(row: Notification, alert: Alert) -> bool:
    if alert.severity == RiskBand.CRITICAL and row.event == NotificationEvent.OPENED:
        return True
    if row.event == NotificationEvent.ESCALATED and ":critical" in row.event_key:
        return True
    return False


def _select_template(
    row: Notification,
    alert: Alert,
    *,
    workspace_name: str,
    product_label: str,
    severity: str,
    probability: str | None,
    app_url: str | None,
) -> templates.RenderedEmail:
    if row.event == NotificationEvent.ESCALATED:
        parts = row.event_key.split(":")
        from_sev = parts[1] if len(parts) >= 3 else "unknown"
        to_sev = parts[2] if len(parts) >= 3 else severity
        if to_sev == RiskBand.CRITICAL.value:
            return templates.critical_escalation(
                workspace_name=workspace_name,
                product_label=product_label,
                from_severity=from_sev,
                to_severity=to_sev,
                probability=probability,
                app_url=app_url,
            )
        return templates.escalation(
            workspace_name=workspace_name,
            product_label=product_label,
            from_severity=from_sev,
            to_severity=to_sev,
            probability=probability,
            app_url=app_url,
        )
    if alert.alert_type == AlertType.REORDER_POINT_REACHED:
        return templates.reorder_alert(
            workspace_name=workspace_name,
            product_label=product_label,
            severity=severity,
            app_url=app_url,
        )
    return templates.stockout_alert(
        workspace_name=workspace_name,
        product_label=product_label,
        severity=severity,
        probability=probability,
        app_url=app_url,
    )
