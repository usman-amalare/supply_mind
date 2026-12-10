"""Sales import request and response models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from supplymind.db.enums import CsvImportStatus, CsvRowStatus

DateFormat = Literal["iso"]
DuplicatePolicy = Literal["skip", "replace", "reject"]


class SalesImportView(BaseModel):
    id: UUID
    status: CsvImportStatus
    original_name: str
    file_sha256: str
    date_format: str | None
    duplicate_policy: str | None
    deduct_from_stock: bool
    row_count: int | None
    valid_row_count: int | None
    error_row_count: int | None
    error_summary: str | None
    created_at: datetime


class SalesImportRowView(BaseModel):
    id: UUID
    import_id: UUID
    row_number: int
    status: CsvRowStatus
    error_code: str | None
    parsed: dict[str, object] | None


class SalesDailyView(BaseModel):
    id: UUID
    product_id: UUID
    sale_date: date
    quantity: Decimal
    import_id: UUID | None


class SalesCoverageView(BaseModel):
    product_id: UUID
    covered_from: date
    covered_to: date


class SalesImportCommitResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    import_id: UUID
    status: CsvImportStatus
    committed_rows: int
    skipped_duplicates: int
    replaced_rows: int
    stock_adjustments: int
