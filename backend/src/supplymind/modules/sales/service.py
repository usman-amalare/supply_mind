"""Sales CSV upload, preview staging, and commit."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.ids import new_id
from supplymind.core.pagination import Page
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import CsvImportStatus, CsvRowStatus, StockReason
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.catalog.repository import CatalogRepository
from supplymind.modules.inventory.service import InventoryService
from supplymind.modules.risk.triggers import schedule_product_risk_recalc
from supplymind.modules.sales.models import CsvImport, CsvImportRow, SalesDaily
from supplymind.modules.sales.parser import (
    DateFormat,
    DuplicatePolicy,
    ParsedSaleRow,
    parse_sales_csv,
    sha256_hex,
)
from supplymind.modules.sales.repository import SalesRepository
from supplymind.modules.sales.schemas import (
    SalesCoverageView,
    SalesDailyView,
    SalesImportCommitResult,
    SalesImportRowView,
    SalesImportView,
)

_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)


class SalesService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        actor_id: UUID,
        request_id: str | None,
        settings: Settings,
        clock: Clock,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = SalesRepository(session, tenant)
        self._catalog = CatalogRepository(session, tenant)
        self._audit = AuditRepository(session)
        self._inventory = InventoryService(
            session,
            tenant,
            actor_id=actor_id,
            request_id=request_id,
        )
        self._actor_id = actor_id
        self._request_id = request_id
        self._settings = settings
        self._clock = clock

    def upload(
        self,
        *,
        filename: str,
        content_type: str | None,
        payload: bytes,
        date_format: DateFormat,
        duplicate_policy: DuplicatePolicy,
        deduct_from_stock: bool,
    ) -> SalesImportView:
        _validate_upload_meta(filename, content_type, payload, self._settings.csv_max_bytes)
        digest = sha256_hex(payload)
        existing = self._repo.find_by_sha256(digest)
        if existing is not None:
            raise AppError(
                "duplicate_import_file",
                "An import with the same file content already exists.",
                status_code=409,
                details={"import_id": str(existing.id), "status": existing.status.value},
            )

        parsed_rows, file_error = parse_sales_csv(
            payload,
            max_rows=self._settings.csv_max_rows,
            date_format=date_format,
        )
        import_row = CsvImport(
            id=new_id(),
            status=CsvImportStatus.FAILED if file_error else CsvImportStatus.PREVIEWED,
            file_sha256=digest,
            original_name=_safe_filename(filename),
            date_format=date_format,
            duplicate_policy=duplicate_policy,
            deduct_from_stock=deduct_from_stock,
            row_count=0 if file_error else len(parsed_rows),
            valid_row_count=0,
            error_row_count=0,
            error_summary=file_error,
        )
        self._repo.add_import(import_row)
        self._session.flush()

        if file_error is None:
            valid = 0
            errors = 0
            for parsed in parsed_rows:
                status, error_code, stored = self._classify_row(parsed)
                if status == CsvRowStatus.VALID:
                    valid += 1
                else:
                    errors += 1
                self._repo.add_import_row(
                    CsvImportRow(
                        id=new_id(),
                        import_id=import_row.id,
                        row_number=parsed.row_number,
                        parsed=stored,
                        status=status,
                        error_code=error_code,
                    )
                )
            import_row.valid_row_count = valid
            import_row.error_row_count = errors
            if valid == 0:
                import_row.status = CsvImportStatus.FAILED
                import_row.error_summary = "no_valid_rows"

        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="sales_import_uploaded",
            entity_type="csv_import",
            entity_id=import_row.id,
            before=None,
            after={
                "status": import_row.status.value,
                "original_name": import_row.original_name,
                "file_sha256": import_row.file_sha256,
                "valid_row_count": import_row.valid_row_count,
                "error_row_count": import_row.error_row_count,
            },
            request_id=self._request_id,
        )
        self._session.commit()
        return _import_view(import_row)

    def list_imports(self, *, page: int, page_size: int) -> Page[SalesImportView]:
        rows, total = self._repo.list_imports(page=page, page_size=page_size)
        return Page(
            items=[_import_view(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_import(self, import_id: UUID) -> SalesImportView:
        row = self._repo.get_import(import_id)
        if row is None:
            raise _NOT_FOUND
        return _import_view(row)

    def list_rows(
        self,
        import_id: UUID,
        *,
        page: int,
        page_size: int,
        status: CsvRowStatus | None,
    ) -> Page[SalesImportRowView]:
        if self._repo.get_import(import_id) is None:
            raise _NOT_FOUND
        rows, total = self._repo.list_import_rows(
            import_id,
            page=page,
            page_size=page_size,
            status=status,
        )
        return Page(
            items=[_row_view(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def commit(self, import_id: UUID) -> SalesImportCommitResult:
        import_row = self._repo.get_import(import_id, for_update=True)
        if import_row is None:
            raise _NOT_FOUND
        if import_row.status == CsvImportStatus.COMMITTED:
            return SalesImportCommitResult(
                import_id=import_row.id,
                status=import_row.status,
                committed_rows=import_row.valid_row_count or 0,
                skipped_duplicates=0,
                replaced_rows=0,
                stock_adjustments=0,
            )
        if import_row.status != CsvImportStatus.PREVIEWED:
            raise AppError(
                "import_not_committable",
                "Only previewed imports can be committed.",
                status_code=409,
                details={"status": import_row.status.value},
            )
        if not import_row.valid_row_count:
            raise AppError(
                "import_not_committable",
                "This import has no valid rows to commit.",
                status_code=409,
            )

        policy = _duplicate_policy(import_row.duplicate_policy)
        committed = 0
        skipped = 0
        replaced = 0
        coverage_bounds: dict[UUID, tuple[date, date]] = {}
        stock_ops: list[tuple[UUID, Decimal, StockReason, str, str]] = []

        try:
            for row in self._repo.valid_rows_for_import(import_row.id):
                parsed = row.parsed or {}
                product_id_raw = parsed.get("product_id")
                sale_date_raw = parsed.get("sale_date")
                quantity_raw = parsed.get("quantity")
                if (
                    not isinstance(product_id_raw, str)
                    or not isinstance(sale_date_raw, str)
                    or not isinstance(quantity_raw, str)
                ):
                    raise AppError(
                        "import_corrupt",
                        "A staged import row is missing parsed values.",
                        status_code=409,
                    )
                product_id = UUID(product_id_raw)
                sale_date = date.fromisoformat(sale_date_raw)
                qty = Decimal(quantity_raw)
                existing = self._repo.get_sale(product_id, sale_date)
                if existing is not None:
                    if policy == "reject":
                        raise AppError(
                            "sales_duplicate",
                            "A sale already exists for that product and date.",
                            status_code=409,
                            details={
                                "product_id": str(product_id),
                                "sale_date": sale_date_raw,
                            },
                        )
                    if policy == "skip":
                        skipped += 1
                        continue
                    old_qty = existing.quantity
                    old_import_id = existing.import_id
                    existing.quantity = qty
                    existing.import_id = import_row.id
                    replaced += 1
                    if import_row.deduct_from_stock:
                        if old_import_id is not None:
                            prior = self._repo.get_import(old_import_id)
                            if prior is not None and prior.deduct_from_stock and old_qty > 0:
                                stock_ops.append(
                                    (
                                        product_id,
                                        old_qty,
                                        StockReason.CORRECTION,
                                        "Reverse prior sales-import stock deduction before replace",
                                        (
                                            f"csv_import_reverse:{import_row.id}:"
                                            f"{product_id}:{sale_date_raw}"
                                        ),
                                    )
                                )
                        if qty > 0:
                            stock_ops.append(
                                (
                                    product_id,
                                    -qty,
                                    StockReason.SALE_DEDUCTION,
                                    "Sales import stock deduction after replace",
                                    f"csv_import:{import_row.id}:{product_id}:{sale_date_raw}",
                                )
                            )
                else:
                    self._repo.add_sale(
                        SalesDaily(
                            id=new_id(),
                            product_id=product_id,
                            sale_date=sale_date,
                            quantity=qty,
                            import_id=import_row.id,
                        )
                    )
                    committed += 1
                    if import_row.deduct_from_stock and qty > 0:
                        stock_ops.append(
                            (
                                product_id,
                                -qty,
                                StockReason.SALE_DEDUCTION,
                                "Sales import stock deduction",
                                f"csv_import:{import_row.id}:{product_id}:{sale_date_raw}",
                            )
                        )
                current = coverage_bounds.get(product_id)
                if current is None:
                    coverage_bounds[product_id] = (sale_date, sale_date)
                else:
                    coverage_bounds[product_id] = (
                        min(current[0], sale_date),
                        max(current[1], sale_date),
                    )

            for product_id, (covered_from, covered_to) in coverage_bounds.items():
                self._repo.upsert_coverage(product_id, covered_from, covered_to)

            stock_adjustments = 0
            for product_id, delta, reason, note, source_ref in stock_ops:
                self._inventory.apply_delta_uncommitted(
                    product_id,
                    delta=delta,
                    reason=reason,
                    note=note,
                    source_ref=source_ref,
                )
                stock_adjustments += 1

            import_row.status = CsvImportStatus.COMMITTED
            self._audit.append(
                workspace_id=self._tenant.workspace_id,
                actor=str(self._actor_id),
                action="sales_import_committed",
                entity_type="csv_import",
                entity_id=import_row.id,
                before={"status": CsvImportStatus.PREVIEWED.value},
                after={
                    "status": CsvImportStatus.COMMITTED.value,
                    "committed_rows": committed,
                    "skipped_duplicates": skipped,
                    "replaced_rows": replaced,
                    "stock_adjustments": stock_adjustments,
                },
                request_id=self._request_id,
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        for product_id in coverage_bounds:
            schedule_product_risk_recalc(
                self._session,
                self._tenant,
                product_id,
                clock=self._clock,
                settings=self._settings,
                request_id=self._request_id,
            )

        return SalesImportCommitResult(
            import_id=import_row.id,
            status=CsvImportStatus.COMMITTED,
            committed_rows=committed,
            skipped_duplicates=skipped,
            replaced_rows=replaced,
            stock_adjustments=stock_adjustments,
        )

    def list_sales_daily(
        self,
        product_id: UUID,
        *,
        page: int,
        page_size: int,
        date_from: date | None,
        date_to: date | None,
    ) -> Page[SalesDailyView]:
        if self._catalog.get_product(product_id) is None:
            raise _NOT_FOUND
        rows, total = self._repo.list_sales_for_product(
            product_id,
            page=page,
            page_size=page_size,
            date_from=date_from,
            date_to=date_to,
        )
        return Page(
            items=[
                SalesDailyView(
                    id=row.id,
                    product_id=row.product_id,
                    sale_date=row.sale_date,
                    quantity=row.quantity,
                    import_id=row.import_id,
                )
                for row in rows
            ],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_coverage(self, product_id: UUID) -> SalesCoverageView:
        if self._catalog.get_product(product_id) is None:
            raise _NOT_FOUND
        coverage = self._repo.get_coverage(product_id)
        if coverage is None:
            raise AppError(
                "coverage_missing",
                "No sales coverage exists for this product.",
                status_code=404,
            )
        return SalesCoverageView(
            product_id=coverage.product_id,
            covered_from=coverage.covered_from,
            covered_to=coverage.covered_to,
        )

    def _classify_row(
        self,
        parsed: ParsedSaleRow,
    ) -> tuple[CsvRowStatus, str | None, dict[str, object]]:
        stored: dict[str, object] = {
            "sku": parsed.sku,
            "sale_date": parsed.sale_date.isoformat() if parsed.sale_date else None,
            "quantity": str(parsed.quantity) if parsed.quantity is not None else None,
            "raw": parsed.raw,
        }
        if parsed.status == "error":
            return CsvRowStatus.ERROR, parsed.error_code, stored
        if parsed.status == "duplicate":
            return CsvRowStatus.DUPLICATE, parsed.error_code, stored
        assert parsed.sku is not None
        product = self._catalog.get_product_by_lower_sku(parsed.sku, include_archived=False)
        if product is None:
            return CsvRowStatus.UNKNOWN_SKU, "unknown_sku", stored
        stored["product_id"] = str(product.id)
        return CsvRowStatus.VALID, None, stored


def _duplicate_policy(value: str | None) -> DuplicatePolicy:
    if value in {"skip", "replace", "reject"}:
        return value  # type: ignore[return-value]
    return "skip"


def _validate_upload_meta(
    filename: str,
    content_type: str | None,
    payload: bytes,
    max_bytes: int,
) -> None:
    if not payload:
        raise AppError(
            "validation_error",
            "Request validation failed",
            status_code=422,
            details={"field": "file", "reason": "empty"},
        )
    if len(payload) > max_bytes:
        raise AppError(
            "payload_too_large",
            "The CSV file exceeds the configured size limit.",
            status_code=413,
            details={"max_bytes": max_bytes},
        )
    lower = filename.casefold()
    if not lower.endswith(".csv"):
        raise AppError(
            "validation_error",
            "Request validation failed",
            status_code=422,
            details={"field": "file", "reason": "extension"},
        )
    if content_type:
        normalized = content_type.split(";", 1)[0].strip().casefold()
        allowed = {
            "text/csv",
            "application/csv",
            "application/vnd.ms-excel",
            "text/plain",
            "application/octet-stream",
        }
        if normalized not in allowed:
            raise AppError(
                "validation_error",
                "Request validation failed",
                status_code=422,
                details={"field": "file", "reason": "content_type"},
            )


def _safe_filename(filename: str) -> str:
    base = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not base:
        return "sales.csv"
    return base[:255]


def _import_view(row: CsvImport) -> SalesImportView:
    return SalesImportView(
        id=row.id,
        status=row.status,
        original_name=row.original_name,
        file_sha256=row.file_sha256,
        date_format=row.date_format,
        duplicate_policy=row.duplicate_policy,
        deduct_from_stock=row.deduct_from_stock,
        row_count=row.row_count,
        valid_row_count=row.valid_row_count,
        error_row_count=row.error_row_count,
        error_summary=row.error_summary,
        created_at=row.created_at,
    )


def _row_view(row: CsvImportRow) -> SalesImportRowView:
    return SalesImportRowView(
        id=row.id,
        import_id=row.import_id,
        row_number=row.row_number,
        status=row.status,
        error_code=row.error_code,
        parsed=row.parsed,
    )
