"""Build §12.2 explanation requests from persisted risk snapshots only."""

from __future__ import annotations

from typing import Any

from supplymind.modules.alerts.models import Alert
from supplymind.modules.catalog.models import Product
from supplymind.modules.explanations.constants import (
    ALLOWED_ACTIONS,
    FACTOR_IDS,
    PROMPT_VERSION,
    SCHEMA_VERSION,
)
from supplymind.modules.explanations.schemas import (
    AllowedAction,
    ExplanationRequest,
    FactorFact,
    FactorId,
    InventoryFacts,
    RiskFacts,
)
from supplymind.modules.risk.models import RiskSnapshot


def build_explanation_request(
    snapshot: RiskSnapshot,
    product: Product,
    *,
    send_product_names: bool,
    alerts: list[Alert] | None = None,
) -> ExplanationRequest:
    evidence = dict(snapshot.evidence or {})
    contributions = dict(snapshot.contributions or {})
    data_quality = dict(snapshot.data_quality or {})
    flags = _string_list(evidence.get("flags"))

    confidence = None if snapshot.confidence is None else snapshot.confidence.value
    band = None if snapshot.risk_band is None else snapshot.risk_band.value

    # §12.2: omit stockout_chance_pct when confidence is low.
    chance_pct: int | None = None
    if snapshot.stockout_probability is not None and confidence != "low":
        chance_pct = int(round(float(snapshot.stockout_probability) * 100))

    risk = RiskFacts(
        band=band,
        stockout_chance_pct=chance_pct,
        days_of_cover=_optional_float(snapshot.days_of_cover),
        expected_arrival_days=_optional_float(evidence.get("expected_arrival_days")),
        confidence=confidence,
    )

    stock = _optional_float(evidence.get("available_stock"))
    if stock is None:
        stock = float(product.current_stock)

    inventory = InventoryFacts(
        stock_on_hand=stock,
        daily_demand=_optional_float(evidence.get("demand_mean")),
        reorder_threshold=float(product.reorder_threshold),
        suggested_reorder_qty=None,  # D-028: formula not defined; omit
    )

    factors = _factor_facts(contributions)
    warnings = _data_warnings(
        flags=flags,
        data_quality=data_quality,
        contributions=contributions,
        evidence=evidence,
        alerts=alerts or [],
        result_status=str(evidence.get("result_status", "ok")),
    )

    label = product.name.strip() if send_product_names and product.name.strip() else "this product"

    return ExplanationRequest(
        schema_version=SCHEMA_VERSION,
        prompt_version=PROMPT_VERSION,
        product_label=label,
        risk=risk,
        inventory=inventory,
        factors=factors,
        data_warnings=warnings,
        allowed_actions=sorted(ALLOWED_ACTIONS),  # type: ignore[arg-type]
    )


def allowed_numeric_values(request: ExplanationRequest) -> set[str]:
    """Canonical numeric tokens permitted in generated prose (for audit)."""
    values: set[str] = set()
    risk = request.risk
    inv = request.inventory
    for raw in (
        risk.stockout_chance_pct,
        risk.days_of_cover,
        risk.expected_arrival_days,
        inv.stock_on_hand,
        inv.daily_demand,
        inv.reorder_threshold,
        inv.suggested_reorder_qty,
    ):
        values.update(_numeric_tokens(raw))
    for factor in request.factors:
        values.update(_numeric_tokens(factor.share_pct))
    # Common rounding variants for percentages and one-decimal cover.
    if risk.stockout_chance_pct is not None:
        values.add(str(risk.stockout_chance_pct))
    return {token for token in values if token}


def _factor_facts(contributions: dict[str, Any]) -> list[FactorFact]:
    rows: list[FactorFact] = []
    factor_evidence = contributions.get("factor_evidence")
    if not isinstance(factor_evidence, dict):
        factor_evidence = {}

    # Always include stock_position when contributions report it.
    stock_risk = contributions.get("stock_position")
    stock_share = _stock_position_share(contributions)
    stock_tier = "data_estimated"
    stock_meta = factor_evidence.get("stock_position")
    if isinstance(stock_meta, dict) and isinstance(stock_meta.get("evidence_tier"), str):
        stock_tier = stock_meta["evidence_tier"]
    if stock_risk is not None or "stock_position" in FACTOR_IDS:
        rows.append(
            FactorFact(
                id="stock_position",
                share_pct=stock_share,
                evidence_tier=stock_tier,
                fresh=_fresh_flag(stock_meta if isinstance(stock_meta, dict) else None),
            )
        )

    for fid in ("vendor_reliability", "seasonality", "fx_rate"):
        payload = contributions.get(fid)
        meta = factor_evidence.get(fid)
        if not isinstance(meta, dict):
            meta = {}
        if payload is None and not meta:
            # Still surface excluded factors from excluded list.
            excluded = contributions.get("excluded")
            if isinstance(excluded, list):
                match = next(
                    (item for item in excluded if isinstance(item, dict) and item.get("id") == fid),
                    None,
                )
                if match is None:
                    continue
                tier = str(match.get("evidence_tier") or "insufficient")
                rows.append(
                    FactorFact(
                        id=fid,
                        share_pct=None,
                        evidence_tier=tier,
                        fresh=_fresh_flag(match),
                    )
                )
                continue
            continue

        tier = "insufficient"
        if isinstance(payload, dict) and isinstance(payload.get("evidence_tier"), str):
            tier = payload["evidence_tier"]
        elif isinstance(meta.get("evidence_tier"), str):
            tier = meta["evidence_tier"]

        share_pct: int | None = None
        if isinstance(payload, dict) and payload.get("share") is not None:
            if tier != "insufficient":
                share_pct = int(round(float(payload["share"]) * 100 / 5.0) * 5)

        rows.append(
            FactorFact(
                id=fid,
                share_pct=share_pct,
                evidence_tier=tier,
                fresh=_fresh_flag(
                    meta if meta else (payload if isinstance(payload, dict) else None)
                ),
            )
        )
    return rows


def _stock_position_share(contributions: dict[str, Any]) -> int | None:
    if not contributions.get("shares_presented"):
        return None
    risk_all = contributions.get("risk_all")
    stock = contributions.get("stock_position")
    if risk_all is None or stock is None:
        return None
    try:
        total = float(risk_all)
        if total <= 0:
            return None
        # When selectable factors have shares, stock_position is baseline risk(∅),
        # not a Shapley share. Present rounded relative weight only when alone.
        quantifiable = contributions.get("quantifiable_factors")
        if isinstance(quantifiable, list) and len(quantifiable) > 0:
            return None
        return int(round(100 / 5.0) * 5)
    except (TypeError, ValueError):
        return None


def _data_warnings(
    *,
    flags: list[str],
    data_quality: dict[str, Any],
    contributions: dict[str, Any],
    evidence: dict[str, Any],
    alerts: list[Alert],
    result_status: str,
) -> list[str]:
    warnings: list[str] = []
    for flag in flags:
        warnings.append(flag)
    if result_status == "insufficient_evidence":
        warnings.append("insufficient_evidence")
    if data_quality.get("status") == "insufficient":
        warnings.append("data_quality_insufficient")
    for key, value in data_quality.items():
        if not isinstance(key, str) or not isinstance(value, str):
            continue
        if key.endswith("_status") and value in {"insufficient", "stale"}:
            warnings.append(f"{key}:{value}")
        elif value in {"stale", "insufficient"}:
            warnings.append(f"{key}_{value}")
    excluded = contributions.get("excluded")
    if isinstance(excluded, list):
        for item in excluded:
            if isinstance(item, dict) and item.get("id"):
                reason = item.get("reason") or item.get("evidence_tier") or "excluded"
                warnings.append(f"factor_excluded:{item['id']}:{reason}")
    for alert in alerts:
        warnings.append(f"alert:{alert.alert_type.value}:{alert.status.value}")
    # Deduplicate while preserving order.
    seen: set[str] = set()
    ordered: list[str] = []
    for item in warnings:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _fresh_flag(meta: dict[str, Any] | None) -> bool | None:
    if meta is None:
        return None
    fresh = meta.get("fresh")
    if isinstance(fresh, bool):
        return fresh
    details = meta.get("details")
    if isinstance(details, dict):
        nested = details.get("fresh")
        if isinstance(nested, bool):
            return nested
        if details.get("stale") is True:
            return False
    return None


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if item is not None]


def _numeric_tokens(value: object) -> set[str]:
    if value is None:
        return set()
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return set()
    tokens = {str(int(number)) if number == int(number) else str(number)}
    tokens.add(f"{number:.1f}")
    tokens.add(f"{number:.2f}")
    tokens.add(f"{number:.0f}")
    return tokens


# Re-export for typing convenience in callers
__all__ = [
    "AllowedAction",
    "ExplanationRequest",
    "FactorId",
    "allowed_numeric_values",
    "build_explanation_request",
]
