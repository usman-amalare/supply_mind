"""Stable inputs_hash for snapshot idempotency."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any
from uuid import UUID

from supplymind.modules.risk.constants import ENGINE_VERSION
from supplymind.modules.risk.types import RiskInputs


def _jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, dict):
        return {
            str(key): _jsonable(item)
            for key, item in sorted(value.items(), key=lambda x: str(x[0]))
        }
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def canonical_inputs_payload(inputs: RiskInputs) -> dict[str, object]:
    return {
        "engine_version": ENGINE_VERSION,
        "product_id": str(inputs.product_id),
        "workspace_id": str(inputs.workspace_id),
        "as_of": inputs.as_of.isoformat(),
        "stock": format(inputs.stock, "f"),
        "reorder_threshold": format(inputs.reorder_threshold, "f"),
        "sales": [
            {"day": point.day.isoformat(), "quantity": format(point.quantity, "f")}
            for point in sorted(inputs.sales, key=lambda p: p.day)
        ],
        "coverage": (
            None
            if inputs.coverage is None
            else {
                "covered_from": inputs.coverage.covered_from.isoformat(),
                "covered_to": inputs.coverage.covered_to.isoformat(),
            }
        ),
        "primary_vendor_id": (
            None if inputs.primary_vendor_id is None else str(inputs.primary_vendor_id)
        ),
        "typical_lead_time_days": inputs.typical_lead_time_days,
        "delivered_orders": [
            {
                "order_date": row.order_date.isoformat(),
                "expected_date": row.expected_date.isoformat(),
                "actual_delivery_date": row.actual_delivery_date.isoformat(),
            }
            for row in inputs.delivered_orders
        ],
        "open_orders": [
            {
                "expected_date": row.expected_date.isoformat(),
                "qty_outstanding": format(row.qty_outstanding, "f"),
            }
            for row in inputs.open_orders
        ],
        "last_stock_adjustment_at": (
            None
            if inputs.last_stock_adjustment_at is None
            else inputs.last_stock_adjustment_at.isoformat()
        ),
        "alert_thresholds": _jsonable(inputs.alert_thresholds),
        "enabled_risk_factors": list(inputs.enabled_risk_factors),
        "imports_goods": inputs.imports_goods,
        "seasonality_multiplier": inputs.seasonality_multiplier,
        "fx_delay": (
            None
            if inputs.fx_delay is None
            else {
                "delta_fx_days": inputs.fx_delay.delta_fx_days,
                "beta": inputs.fx_delay.beta,
                "beta_tier": inputs.fx_delay.beta_tier,
                "included": inputs.fx_delay.included,
                "reason": inputs.fx_delay.reason,
            }
        ),
        "seasonality_sales": [
            {"day": point.day.isoformat(), "quantity": format(point.quantity, "f")}
            for point in sorted(inputs.seasonality_sales, key=lambda p: p.day)
        ],
    }


def inputs_hash(inputs: RiskInputs) -> str:
    payload = canonical_inputs_payload(inputs)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
