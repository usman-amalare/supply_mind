"""Tenant-scoped explanation and AI usage persistence."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.repository import TenantRepository
from supplymind.modules.explanations.models import AiUsage, Explanation


class ExplanationRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add(self, row: Explanation) -> Explanation:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get(self, explanation_id: UUID) -> Explanation | None:
        return self._session.scalar(
            select(Explanation).where(
                Explanation.workspace_id == self.workspace_id,
                Explanation.id == explanation_id,
            )
        )

    def get_by_snapshot_hash(self, snapshot_id: UUID, input_hash: str) -> Explanation | None:
        return self._session.scalar(
            select(Explanation).where(
                Explanation.workspace_id == self.workspace_id,
                Explanation.snapshot_id == snapshot_id,
                Explanation.input_hash == input_hash,
            )
        )

    def latest_for_snapshot(self, snapshot_id: UUID) -> Explanation | None:
        return self._session.scalar(
            select(Explanation)
            .where(
                Explanation.workspace_id == self.workspace_id,
                Explanation.snapshot_id == snapshot_id,
            )
            .order_by(Explanation.created_at.desc(), Explanation.id.desc())
            .limit(1)
        )


class AiUsageRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def get_for_update(self, period: date) -> AiUsage | None:
        return self._session.scalar(
            select(AiUsage)
            .where(
                AiUsage.workspace_id == self.workspace_id,
                AiUsage.period == period,
            )
            .with_for_update()
        )

    def get(self, period: date) -> AiUsage | None:
        return self._session.scalar(
            select(AiUsage).where(
                AiUsage.workspace_id == self.workspace_id,
                AiUsage.period == period,
            )
        )

    def add(self, row: AiUsage) -> AiUsage:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def ensure_period(self, period: date) -> AiUsage:
        row = self.get_for_update(period)
        if row is not None:
            return row
        row = AiUsage(
            period=period,
            requests=0,
            prompt_tokens=0,
            completion_tokens=0,
            estimated_cost=Decimal("0"),
            blocked_requests=0,
        )
        self.add(row)
        self._session.flush()
        locked = self.get_for_update(period)
        assert locked is not None
        return locked
