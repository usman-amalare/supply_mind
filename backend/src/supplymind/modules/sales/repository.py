"""Tenant-scoped sales import and daily sales persistence."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import CsvImportStatus, CsvRowStatus
from supplymind.db.repository import TenantRepository
from supplymind.modules.sales.models import CsvImport, CsvImportRow, SalesCoverage, SalesDaily


class SalesRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add_import(self, row: CsvImport) -> CsvImport:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def add_import_row(self, row: CsvImportRow) -> CsvImportRow:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get_import(self, import_id: UUID, *, for_update: bool = False) -> CsvImport | None:
        statement = select(CsvImport).where(
            CsvImport.workspace_id == self.workspace_id,
            CsvImport.id == import_id,
        )
        if for_update:
            statement = statement.with_for_update()
        return self._session.scalar(statement)

    def find_by_sha256(self, digest: str) -> CsvImport | None:
        return self._session.scalar(
            select(CsvImport)
            .where(
                CsvImport.workspace_id == self.workspace_id,
                CsvImport.file_sha256 == digest,
                CsvImport.status.in_(
                    (
                        CsvImportStatus.UPLOADED,
                        CsvImportStatus.PREVIEWED,
                        CsvImportStatus.COMMITTED,
                    )
                ),
            )
            .order_by(CsvImport.created_at.desc())
            .limit(1)
        )

    def list_imports(self, *, page: int, page_size: int) -> tuple[list[CsvImport], int]:
        filters = [CsvImport.workspace_id == self.workspace_id]
        total = int(
            self._session.scalar(select(func.count()).select_from(CsvImport).where(*filters)) or 0
        )
        rows = list(
            self._session.scalars(
                select(CsvImport)
                .where(*filters)
                .order_by(CsvImport.created_at.desc(), CsvImport.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def list_import_rows(
        self,
        import_id: UUID,
        *,
        page: int,
        page_size: int,
        status: CsvRowStatus | None,
    ) -> tuple[list[CsvImportRow], int]:
        filters = [
            CsvImportRow.workspace_id == self.workspace_id,
            CsvImportRow.import_id == import_id,
        ]
        if status is not None:
            filters.append(CsvImportRow.status == status)
        total = int(
            self._session.scalar(select(func.count()).select_from(CsvImportRow).where(*filters))
            or 0
        )
        rows = list(
            self._session.scalars(
                select(CsvImportRow)
                .where(*filters)
                .order_by(CsvImportRow.row_number.asc(), CsvImportRow.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def valid_rows_for_import(self, import_id: UUID) -> list[CsvImportRow]:
        return list(
            self._session.scalars(
                select(CsvImportRow)
                .where(
                    CsvImportRow.workspace_id == self.workspace_id,
                    CsvImportRow.import_id == import_id,
                    CsvImportRow.status == CsvRowStatus.VALID,
                )
                .order_by(CsvImportRow.row_number.asc())
            )
        )

    def get_sale(self, product_id: UUID, sale_date: date) -> SalesDaily | None:
        return self._session.scalar(
            select(SalesDaily).where(
                SalesDaily.workspace_id == self.workspace_id,
                SalesDaily.product_id == product_id,
                SalesDaily.sale_date == sale_date,
            )
        )

    def add_sale(self, row: SalesDaily) -> SalesDaily:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def list_sales_for_product(
        self,
        product_id: UUID,
        *,
        page: int,
        page_size: int,
        date_from: date | None,
        date_to: date | None,
    ) -> tuple[list[SalesDaily], int]:
        filters = [
            SalesDaily.workspace_id == self.workspace_id,
            SalesDaily.product_id == product_id,
        ]
        if date_from is not None:
            filters.append(SalesDaily.sale_date >= date_from)
        if date_to is not None:
            filters.append(SalesDaily.sale_date <= date_to)
        total = int(
            self._session.scalar(select(func.count()).select_from(SalesDaily).where(*filters)) or 0
        )
        rows = list(
            self._session.scalars(
                select(SalesDaily)
                .where(*filters)
                .order_by(SalesDaily.sale_date.desc(), SalesDaily.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def get_coverage(self, product_id: UUID) -> SalesCoverage | None:
        return self._session.scalar(
            select(SalesCoverage)
            .where(
                SalesCoverage.workspace_id == self.workspace_id,
                SalesCoverage.product_id == product_id,
            )
            .order_by(SalesCoverage.covered_from.asc(), SalesCoverage.id.asc())
            .limit(1)
        )

    def upsert_coverage(
        self,
        product_id: UUID,
        covered_from: date,
        covered_to: date,
    ) -> SalesCoverage:
        existing = self.get_coverage(product_id)
        if existing is None:
            row = SalesCoverage(
                product_id=product_id,
                covered_from=covered_from,
                covered_to=covered_to,
            )
            row.workspace_id = self.workspace_id
            self._session.add(row)
            return row
        existing.covered_from = min(existing.covered_from, covered_from)
        existing.covered_to = max(existing.covered_to, covered_to)
        return existing
