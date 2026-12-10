"""Tenant-scoped risk snapshot persistence."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.repository import TenantRepository
from supplymind.modules.risk.models import RiskSnapshot


class RiskRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add(self, row: RiskSnapshot) -> RiskSnapshot:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get(self, snapshot_id: UUID) -> RiskSnapshot | None:
        return self._session.scalar(
            select(RiskSnapshot).where(
                RiskSnapshot.workspace_id == self.workspace_id,
                RiskSnapshot.id == snapshot_id,
            )
        )

    def get_by_inputs_hash(self, product_id: UUID, inputs_hash: str) -> RiskSnapshot | None:
        return self._session.scalar(
            select(RiskSnapshot).where(
                RiskSnapshot.workspace_id == self.workspace_id,
                RiskSnapshot.product_id == product_id,
                RiskSnapshot.inputs_hash == inputs_hash,
            )
        )

    def latest_for_product(self, product_id: UUID) -> RiskSnapshot | None:
        return self._session.scalar(
            select(RiskSnapshot)
            .where(
                RiskSnapshot.workspace_id == self.workspace_id,
                RiskSnapshot.product_id == product_id,
            )
            .order_by(RiskSnapshot.computed_at.desc(), RiskSnapshot.id.desc())
            .limit(1)
        )

    def list_for_product(
        self,
        product_id: UUID,
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[RiskSnapshot], int]:
        filters = [
            RiskSnapshot.workspace_id == self.workspace_id,
            RiskSnapshot.product_id == product_id,
        ]
        total = int(
            self._session.scalar(select(func.count()).select_from(RiskSnapshot).where(*filters))
            or 0
        )
        rows = list(
            self._session.scalars(
                select(RiskSnapshot)
                .where(*filters)
                .order_by(RiskSnapshot.computed_at.desc(), RiskSnapshot.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def list_latest_per_product(
        self,
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[RiskSnapshot], int]:
        latest = (
            select(
                RiskSnapshot.product_id.label("product_id"),
                func.max(RiskSnapshot.computed_at).label("max_computed"),
            )
            .where(RiskSnapshot.workspace_id == self.workspace_id)
            .group_by(RiskSnapshot.product_id)
            .subquery()
        )
        total = int(self._session.scalar(select(func.count()).select_from(latest)) or 0)
        rows = list(
            self._session.scalars(
                select(RiskSnapshot)
                .join(
                    latest,
                    (RiskSnapshot.product_id == latest.c.product_id)
                    & (RiskSnapshot.computed_at == latest.c.max_computed)
                    & (RiskSnapshot.workspace_id == self.workspace_id),
                )
                .order_by(RiskSnapshot.computed_at.desc(), RiskSnapshot.product_id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total
