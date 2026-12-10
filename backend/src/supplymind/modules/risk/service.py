"""Assess products, persist snapshots, schedule recalculation jobs."""

from __future__ import annotations

import logging
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.ids import new_id
from supplymind.core.pagination import Page
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import ConfidenceLevel, RiskBand
from supplymind.modules.jobs.service import JobService
from supplymind.modules.risk.engine import assess
from supplymind.modules.risk.gather import load_risk_inputs
from supplymind.modules.risk.models import RiskSnapshot
from supplymind.modules.risk.repository import RiskRepository
from supplymind.modules.risk.schemas import RiskRecalculateResponse, RiskSnapshotView
from supplymind.modules.risk.types import AssessmentResult

_logger = logging.getLogger("supplymind.risk")
_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)


class RiskService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        settings: Settings,
        request_id: str | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = RiskRepository(session, tenant)
        self._clock = clock
        self._settings = settings
        self._request_id = request_id

    def latest(self, product_id: UUID) -> RiskSnapshotView:
        row = self._repo.latest_for_product(product_id)
        if row is None:
            raise _NOT_FOUND
        return _view(row)

    def history(self, product_id: UUID, *, page: int, page_size: int) -> Page[RiskSnapshotView]:
        # Ensure product exists via a latest-or-empty check through gather
        now = self._clock.now()
        inputs = load_risk_inputs(
            self._session,
            self._tenant,
            product_id,
            as_of=now.date(),
            now=now,
            staleness_hours=self._settings.fx_staleness_hours,
        )
        if inputs is None:
            raise _NOT_FOUND
        rows, total = self._repo.list_for_product(product_id, page=page, page_size=page_size)
        return Page(
            items=[_view(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def list_latest(self, *, page: int, page_size: int) -> Page[RiskSnapshotView]:
        rows, total = self._repo.list_latest_per_product(page=page, page_size=page_size)
        return Page(
            items=[_view(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def recalculate(self, product_id: UUID) -> RiskRecalculateResponse:
        now = self._clock.now()
        inputs = load_risk_inputs(
            self._session,
            self._tenant,
            product_id,
            as_of=now.date(),
            now=now,
            staleness_hours=self._settings.fx_staleness_hours,
        )
        if inputs is None:
            raise _NOT_FOUND
        result = assess(inputs, now=now)
        existing = self._repo.get_by_inputs_hash(product_id, result.inputs_hash)
        if existing is not None:
            notification_ids = self._sync_alerts(existing)
            self._session.commit()
            self._enqueue_notifications(notification_ids)
            return RiskRecalculateResponse(snapshot=_view(existing), reused_existing=True)
        row = _to_row(result)
        try:
            self._repo.add(row)
            self._session.flush()
            notification_ids = self._sync_alerts(row)
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            existing = self._repo.get_by_inputs_hash(product_id, result.inputs_hash)
            if existing is None:
                raise
            notification_ids = self._sync_alerts(existing)
            self._session.commit()
            self._enqueue_notifications(notification_ids)
            return RiskRecalculateResponse(snapshot=_view(existing), reused_existing=True)
        self._enqueue_notifications(notification_ids)
        self._session.refresh(row)
        return RiskRecalculateResponse(snapshot=_view(row), reused_existing=False)

    def _sync_alerts(self, snapshot: RiskSnapshot) -> list[UUID]:
        from supplymind.modules.alerts.service import AlertService

        return AlertService(
            self._session,
            self._tenant,
            clock=self._clock,
            request_id=self._request_id,
        ).sync_from_snapshot(snapshot)

    def _enqueue_notifications(self, notification_ids: list[UUID]) -> None:
        from supplymind.modules.notifications.delivery import enqueue_notification_deliveries

        enqueue_notification_deliveries(
            self._session,
            self._tenant,
            notification_ids,
            clock=self._clock,
            settings=self._settings,
            request_id=self._request_id,
        )

    def schedule_recalculate(self, product_id: UUID) -> None:
        """Enqueue a deduped job. Never raises to callers (business path safety)."""
        try:
            jobs = JobService(self._session, clock=self._clock, settings=self._settings)
            jobs.enqueue(
                job_type="risk.recalculate_product",
                payload={"product_id": str(product_id)},
                workspace_id=self._tenant.workspace_id,
                dedupe_key=f"{self._tenant.workspace_id}:risk:product:{product_id}",
                request_id=self._request_id,
            )
        except AppError as exc:
            if exc.code == "duplicate_job":
                return
            _logger.warning(
                "risk recalc enqueue failed code=%s product_id=%s",
                exc.code,
                product_id,
            )
            self._session.rollback()
        except Exception:
            _logger.exception("risk recalc enqueue failed product_id=%s", product_id)
            self._session.rollback()


def _to_row(result: AssessmentResult) -> RiskSnapshot:
    evidence = dict(result.evidence)
    evidence["result_status"] = result.result_status
    evidence["flags"] = list(result.flags)
    evidence["demand_mean"] = result.demand_mean
    evidence["demand_std"] = result.demand_std
    evidence["demand_pattern"] = result.demand_pattern
    evidence["available_stock"] = format(result.stock, "f")
    evidence["expected_arrival_days"] = result.expected_arrival_days
    evidence["expected_shortfall_days"] = result.expected_shortfall_days
    evidence["arrival_pmf"] = result.arrival_pmf
    evidence["confidence_score"] = result.confidence_score
    evidence["reorder_point_reached"] = result.reorder_point_reached
    return RiskSnapshot(
        id=new_id(),
        product_id=result.product_id,
        computed_at=result.computed_at,
        inputs_hash=result.inputs_hash,
        engine_version=result.engine_version,
        stockout_probability=(
            None
            if result.stockout_probability is None
            else Decimal(str(round(result.stockout_probability, 6)))
        ),
        risk_band=None if result.risk_band is None else RiskBand(result.risk_band),
        days_of_cover=(
            None if result.days_of_cover is None else Decimal(str(round(result.days_of_cover, 3)))
        ),
        confidence=(None if result.confidence is None else ConfidenceLevel(result.confidence)),
        evidence=evidence,
        contributions=result.contributions,
        data_quality=result.data_quality,
    )


def _view(row: RiskSnapshot) -> RiskSnapshotView:
    evidence = row.evidence
    return RiskSnapshotView(
        id=row.id,
        product_id=row.product_id,
        computed_at=row.computed_at,
        engine_version=row.engine_version,
        result_status=str(evidence.get("result_status", "ok")),
        stockout_probability=row.stockout_probability,
        risk_band=None if row.risk_band is None else row.risk_band.value,
        days_of_cover=row.days_of_cover,
        expected_arrival_days=_optional_decimal(evidence.get("expected_arrival_days")),
        expected_shortfall_days=_optional_decimal(evidence.get("expected_shortfall_days")),
        confidence=None if row.confidence is None else row.confidence.value,
        confidence_score=_optional_int(evidence.get("confidence_score")),
        demand_mean=_optional_decimal(evidence.get("demand_mean")),
        demand_std=_optional_decimal(evidence.get("demand_std")),
        demand_pattern=(
            str(evidence["demand_pattern"]) if evidence.get("demand_pattern") is not None else None
        ),
        available_stock=_optional_decimal(evidence.get("available_stock")),
        reorder_point_reached=bool(evidence.get("reorder_point_reached", False)),
        flags=_string_list(evidence.get("flags")),
        evidence=row.evidence,
        contributions=row.contributions,
        data_quality=row.data_quality,
        inputs_hash=row.inputs_hash,
    )


def _optional_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float, str)):
        return Decimal(str(value))
    return None


def _optional_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]
