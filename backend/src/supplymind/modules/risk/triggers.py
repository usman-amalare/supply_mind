"""Best-effort risk recalculation scheduling after business mutations."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.tenancy import TenantContext
from supplymind.modules.risk.service import RiskService


def schedule_product_risk_recalc(
    session: Session,
    tenant: TenantContext,
    product_id: UUID,
    *,
    clock: Clock,
    settings: Settings,
    request_id: str | None = None,
) -> None:
    RiskService(
        session,
        tenant,
        clock=clock,
        settings=settings,
        request_id=request_id,
    ).schedule_recalculate(product_id)
