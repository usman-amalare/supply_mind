"""CSV sales-history parsing. Supported columns: sku, sale_date, quantity."""

from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from supplymind.modules.catalog.values import quantity

DateFormat = Literal["iso"]
DuplicatePolicy = Literal["skip", "replace", "reject"]

REQUIRED_HEADERS = ("sku", "sale_date", "quantity")


@dataclass(frozen=True, slots=True)
class ParsedSaleRow:
    row_number: int
    sku: str | None
    sale_date: date | None
    quantity: Decimal | None
    status: str
    error_code: str | None
    raw: dict[str, str]


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def neutralize_cell(value: str) -> str:
    cleaned = value.strip()
    if cleaned and cleaned[0] in {"=", "+", "-", "@"}:
        return "'" + cleaned
    return cleaned


def parse_sales_csv(
    payload: bytes,
    *,
    max_rows: int,
    date_format: DateFormat = "iso",
) -> tuple[list[ParsedSaleRow], str | None]:
    """Return parsed rows and an optional file-level error code."""
    if payload.startswith(b"\xef\xbb\xbf"):
        payload = payload[3:]
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return [], "invalid_encoding"

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return [], "missing_header"
    headers = {_normalize_header(name): name for name in reader.fieldnames if name is not None}
    missing = [name for name in REQUIRED_HEADERS if name not in headers]
    if missing:
        return [], "missing_columns"

    rows: list[ParsedSaleRow] = []
    seen_keys: set[tuple[str, date]] = set()
    for index, raw_row in enumerate(reader, start=2):
        if index - 1 > max_rows:
            return [], "too_many_rows"
        mapped = {
            key: neutralize_cell(str(raw_row.get(original, "") or ""))
            for key, original in headers.items()
        }
        rows.append(_parse_row(index, mapped, date_format=date_format, seen_keys=seen_keys))
    if not rows:
        return [], "empty_file"
    return rows, None


def _normalize_header(value: str) -> str:
    return value.strip().casefold().replace(" ", "_")


def _parse_row(
    row_number: int,
    mapped: dict[str, str],
    *,
    date_format: DateFormat,
    seen_keys: set[tuple[str, date]],
) -> ParsedSaleRow:
    sku_raw = mapped.get("sku", "")
    date_raw = mapped.get("sale_date", "")
    qty_raw = mapped.get("quantity", "")
    sku = sku_raw.strip() or None
    sale_date = _parse_date(date_raw, date_format)
    qty = _parse_quantity(qty_raw)

    if sku is None:
        return ParsedSaleRow(row_number, None, sale_date, qty, "error", "missing_sku", mapped)
    if sale_date is None:
        return ParsedSaleRow(row_number, sku, None, qty, "error", "invalid_date", mapped)
    if qty is None:
        return ParsedSaleRow(row_number, sku, sale_date, None, "error", "invalid_quantity", mapped)

    key = (sku.casefold(), sale_date)
    if key in seen_keys:
        return ParsedSaleRow(
            row_number, sku, sale_date, qty, "duplicate", "duplicate_in_file", mapped
        )
    seen_keys.add(key)
    return ParsedSaleRow(row_number, sku, sale_date, qty, "valid", None, mapped)


def _parse_date(value: str, date_format: DateFormat) -> date | None:
    cleaned = value.strip()
    if not cleaned:
        return None
    if date_format != "iso":
        return None
    try:
        return datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_quantity(value: str) -> Decimal | None:
    cleaned = value.strip()
    if not cleaned:
        return None
    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        return None
    try:
        return quantity(amount)
    except ValueError:
        return None
