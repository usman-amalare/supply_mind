"""Alert lifecycle: open, escalate, acknowledge, resolve, hysteresis auto-resolve."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.core.errors import AppError
from supplymind.core.ids import new_id
from supplymind.core.pagination import Page
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import AlertStatus, AlertType, NotificationEvent, RiskBand
from supplymind.modules.alerts.models import Alert
from supplymind.modules.alerts.repository import AlertRepository
from supplymind.modules.alerts.schemas import AlertView
from supplymind.modules.alerts.thresholds import (
    dedupe_key,
    is_higher_severity,
    parse_thresholds,
    qualifies_stockout,
    should_auto_resolve_stockout,
)
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.notifications.models import (
    NOTIFICATION_STATUS_PENDING_DELIVERY,
    Notification,
)
from supplymind.modules.notifications.repository import NotificationRepository
from supplymind.modules.risk.models import RiskSnapshot
from supplymind.modules.workspaces.models import WorkspaceSettings

_logger = logging.getLogger("supplymind.alerts")
_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)
_SYSTEM_ACTOR = "system:alerts"


class AlertService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        actor_id: UUID | None = None,
        request_id: str | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = AlertRepository(session, tenant)
        self._notifications = NotificationRepository(session, tenant)
        self._audit = AuditRepository(session)
        self._clock = clock
        self._actor_id = actor_id
        self._request_id = request_id

    def list_alerts(
        self,
        *,
        page: int,
        page_size: int,
        status: AlertStatus | None = None,
        product_id: UUID | None = None,
        alert_type: AlertType | None = None,
    ) -> Page[AlertView]:
        rows, total = self._repo.list_alerts(
            page=page,
            page_size=page_size,
            status=status,
            product_id=product_id,
            alert_type=alert_type,
        )
        return Page(
            items=[_view(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get(self, alert_id: UUID) -> AlertView:
        row = self._repo.get(alert_id)
        if row is None:
            raise _NOT_FOUND
        return _view(row)

    def acknowledge(self, alert_id: UUID) -> AlertView:
        row = self._repo.get(alert_id)
        if row is None:
            raise _NOT_FOUND
        if row.status != AlertStatus.OPEN:
            raise AppError(
                "conflict",
                "Only open alerts can be acknowledged.",
                status_code=409,
                details={"status": row.status.value},
            )
        before = _audit_payload(row)
        now = self._clock.now()
        row.status = AlertStatus.ACKNOWLEDGED
        row.acknowledged_at = now
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=self._actor_str(),
            action="alert_acknowledged",
            entity_type="alert",
            entity_id=row.id,
            before=before,
            after=_audit_payload(row),
            request_id=self._request_id,
        )
        self._session.commit()
        self._session.refresh(row)
        return _view(row)

    def resolve(self, alert_id: UUID) -> AlertView:
        row = self._repo.get(alert_id)
        if row is None:
            raise _NOT_FOUND
        if row.status not in (AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED):
            raise AppError(
                "conflict",
                "Only open or acknowledged alerts can be resolved.",
                status_code=409,
                details={"status": row.status.value},
            )
        before = _audit_payload(row)
        now = self._clock.now()
        row.status = AlertStatus.RESOLVED
        row.resolved_at = now
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=self._actor_str(),
            action="alert_resolved",
            entity_type="alert",
            entity_id=row.id,
            before=before,
            after=_audit_payload(row),
            request_id=self._request_id,
        )
        self._session.commit()
        self._session.refresh(row)
        return _view(row)

    def sync_from_snapshot(self, snapshot: RiskSnapshot) -> None:
        """Idempotent lifecycle sync. Does not commit — caller owns the transaction."""
        from sqlalchemy import select

        settings = self._session.scalar(
            select(WorkspaceSettings).where(
                WorkspaceSettings.workspace_id == self._tenant.workspace_id
            )
        )
        thresholds = parse_thresholds(None if settings is None else dict(settings.alert_thresholds))
        prefs = _notification_prefs(None if settings is None else dict(settings.notification_prefs))
        self._sync_stockout(snapshot, thresholds=thresholds, prefs=prefs)
        self._sync_reorder(snapshot, prefs=prefs)

    def _sync_stockout(
        self,
        snapshot: RiskSnapshot,
        *,
        thresholds: dict[str, float],
        prefs: dict[str, object],
    ) -> None:
        active = self._repo.get_active(snapshot.product_id, AlertType.STOCKOUT_RISK)
        probability = (
            None if snapshot.stockout_probability is None else float(snapshot.stockout_probability)
        )
        band = snapshot.risk_band

        if active is not None and probability is not None and active.triggering_band is not None:
            if should_auto_resolve_stockout(
                probability=probability,
                triggering_band=active.triggering_band,
                thresholds=thresholds,
            ):
                self._auto_resolve(active, snapshot_id=snapshot.id)
                active = None

        if not qualifies_stockout(band) or probability is None:
            return

        assert band is not None
        if active is None:
            created = self._open_alert(
                product_id=snapshot.product_id,
                alert_type=AlertType.STOCKOUT_RISK,
                severity=band,
                triggering_band=band,
                snapshot_id=snapshot.id,
            )
            if created is not None:
                self._emit_opened(
                    created,
                    prefs=prefs,
                    bypass_cooldown=band == RiskBand.CRITICAL,
                )
            return

        active.snapshot_id = snapshot.id
        if is_higher_severity(band, active.severity):
            previous = active.severity
            before = _audit_payload(active)
            active.severity = band
            self._audit.append(
                workspace_id=self._tenant.workspace_id,
                actor=_SYSTEM_ACTOR,
                action="alert_escalated",
                entity_type="alert",
                entity_id=active.id,
                before=before,
                after=_audit_payload(active),
                request_id=self._request_id,
            )
            # Escalation records always emit (idempotent event_key). Critical also
            # bypasses the opened-notification cooldown path if ever shared.
            self._emit_escalated(
                active,
                from_severity=previous,
                to_severity=band,
                prefs=prefs,
                bypass_cooldown=band == RiskBand.CRITICAL,
            )

    def _sync_reorder(
        self,
        snapshot: RiskSnapshot,
        *,
        prefs: dict[str, object],
    ) -> None:
        reached = bool(snapshot.evidence.get("reorder_point_reached", False))
        active = self._repo.get_active(snapshot.product_id, AlertType.REORDER_POINT_REACHED)
        if not reached:
            if active is not None:
                self._auto_resolve(active, snapshot_id=snapshot.id)
            return
        if active is not None:
            active.snapshot_id = snapshot.id
            return
        severity = (
            snapshot.risk_band
            if snapshot.risk_band is not None and qualifies_stockout(snapshot.risk_band)
            else RiskBand.MEDIUM
        )
        created = self._open_alert(
            product_id=snapshot.product_id,
            alert_type=AlertType.REORDER_POINT_REACHED,
            severity=severity,
            triggering_band=severity,
            snapshot_id=snapshot.id,
        )
        if created is not None:
            self._emit_opened(created, prefs=prefs, bypass_cooldown=False)

    def _open_alert(
        self,
        *,
        product_id: UUID,
        alert_type: AlertType,
        severity: RiskBand,
        triggering_band: RiskBand,
        snapshot_id: UUID,
    ) -> Alert | None:
        now = self._clock.now()
        row = Alert(
            id=new_id(),
            product_id=product_id,
            alert_type=alert_type,
            severity=severity,
            triggering_band=triggering_band,
            status=AlertStatus.OPEN,
            opened_at=now,
            snapshot_id=snapshot_id,
            dedupe_key=dedupe_key(product_id, alert_type.value),
        )
        try:
            with self._session.begin_nested():
                self._repo.add(row)
                self._session.flush()
        except IntegrityError:
            existing = self._repo.get_active(product_id, alert_type)
            if existing is None:
                _logger.warning(
                    "alert open conflict without active row product_id=%s type=%s",
                    product_id,
                    alert_type.value,
                )
                return None
            existing.snapshot_id = snapshot_id
            return None
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=_SYSTEM_ACTOR,
            action="alert_opened",
            entity_type="alert",
            entity_id=row.id,
            before=None,
            after=_audit_payload(row),
            request_id=self._request_id,
        )
        return row

    def _auto_resolve(self, row: Alert, *, snapshot_id: UUID) -> None:
        before = _audit_payload(row)
        row.status = AlertStatus.AUTO_RESOLVED
        row.resolved_at = self._clock.now()
        row.snapshot_id = snapshot_id
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=_SYSTEM_ACTOR,
            action="alert_auto_resolved",
            entity_type="alert",
            entity_id=row.id,
            before=before,
            after=_audit_payload(row),
            request_id=self._request_id,
        )

    def _emit_opened(
        self,
        alert: Alert,
        *,
        prefs: dict[str, object],
        bypass_cooldown: bool,
    ) -> None:
        self._emit(
            alert,
            event=NotificationEvent.OPENED,
            event_key="opened",
            prefs=prefs,
            bypass_cooldown=bypass_cooldown,
        )

    def _emit_escalated(
        self,
        alert: Alert,
        *,
        from_severity: RiskBand,
        to_severity: RiskBand,
        prefs: dict[str, object],
        bypass_cooldown: bool,
    ) -> None:
        key = f"escalated:{from_severity.value}:{to_severity.value}"
        self._emit(
            alert,
            event=NotificationEvent.ESCALATED,
            event_key=key,
            prefs=prefs,
            bypass_cooldown=bypass_cooldown,
        )

    def _emit(
        self,
        alert: Alert,
        *,
        event: NotificationEvent,
        event_key: str,
        prefs: dict[str, object],
        bypass_cooldown: bool,
    ) -> None:
        recipients = prefs.get("recipient_emails")
        if not isinstance(recipients, list) or not recipients:
            return
        # Per-product cooldown suppresses duplicate *opened* notifications.
        # Escalation rows always record (idempotent event_key). Opening at
        # critical bypasses the opened cooldown (master-prompt §10.7).
        raw_cooldown = prefs.get("cooldown_hours", 24)
        cooldown = raw_cooldown if isinstance(raw_cooldown, int) else 24
        now = self._clock.now()
        if (
            event == NotificationEvent.OPENED
            and not bypass_cooldown
            and self._notifications.product_notified_within(
                alert.product_id, now=now, cooldown_hours=cooldown
            )
        ):
            return
        for recipient in recipients:
            if not isinstance(recipient, str) or not recipient.strip():
                continue
            existing = self._notifications.get_by_event_key(
                alert_id=alert.id,
                event_key=event_key,
                recipient=recipient,
            )
            if existing is not None:
                continue
            row = Notification(
                id=new_id(),
                alert_id=alert.id,
                event=event,
                event_key=event_key,
                recipient=recipient.strip(),
                status=NOTIFICATION_STATUS_PENDING_DELIVERY,
                attempts=0,
                last_error="delivery_deferred_until_stage_13",
            )
            try:
                with self._session.begin_nested():
                    self._notifications.add(row)
                    self._session.flush()
            except IntegrityError:
                continue

    def _actor_str(self) -> str:
        if self._actor_id is None:
            return _SYSTEM_ACTOR
        return str(self._actor_id)


def _notification_prefs(raw: dict[str, object] | None) -> dict[str, object]:
    emails: list[str] = []
    hours = 24
    if isinstance(raw, dict):
        value = raw.get("recipient_emails")
        if isinstance(value, list):
            emails = [str(item) for item in value if isinstance(item, str)]
        cooldown = raw.get("cooldown_hours")
        if isinstance(cooldown, int) and cooldown >= 1:
            hours = cooldown
    return {"recipient_emails": emails, "cooldown_hours": hours}


def _audit_payload(row: Alert) -> dict[str, object]:
    return {
        "id": str(row.id),
        "product_id": str(row.product_id),
        "alert_type": row.alert_type.value,
        "severity": row.severity.value,
        "triggering_band": None if row.triggering_band is None else row.triggering_band.value,
        "status": row.status.value,
        "snapshot_id": str(row.snapshot_id),
        "dedupe_key": row.dedupe_key,
    }


def _view(row: Alert) -> AlertView:
    return AlertView(
        id=row.id,
        product_id=row.product_id,
        alert_type=row.alert_type.value,
        severity=row.severity.value,
        triggering_band=None if row.triggering_band is None else row.triggering_band.value,
        status=row.status.value,
        opened_at=row.opened_at,
        acknowledged_at=row.acknowledged_at,
        resolved_at=row.resolved_at,
        snapshot_id=row.snapshot_id,
        dedupe_key=row.dedupe_key,
    )
