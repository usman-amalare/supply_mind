"""Band edges and hysteresis helpers for alert lifecycle."""

from __future__ import annotations

from supplymind.db.enums import RiskBand

_BAND_RANK = {
    RiskBand.LOW: 0,
    RiskBand.MEDIUM: 1,
    RiskBand.HIGH: 2,
    RiskBand.CRITICAL: 3,
}

DEFAULT_HYSTERESIS = 0.05
DEFAULT_THRESHOLDS = {
    "medium": 0.25,
    "high": 0.50,
    "critical": 0.80,
    "resolve_hysteresis": DEFAULT_HYSTERESIS,
}


def band_rank(band: RiskBand) -> int:
    return _BAND_RANK[band]


def is_higher_severity(new: RiskBand, current: RiskBand) -> bool:
    return band_rank(new) > band_rank(current)


def qualifies_stockout(band: RiskBand | None) -> bool:
    return band is not None and band_rank(band) >= band_rank(RiskBand.MEDIUM)


def lower_edge(band: RiskBand, thresholds: dict[str, float]) -> float:
    """Lower probability boundary of a stock-out band."""
    if band == RiskBand.MEDIUM:
        return float(thresholds.get("medium", DEFAULT_THRESHOLDS["medium"]))
    if band == RiskBand.HIGH:
        return float(thresholds.get("high", DEFAULT_THRESHOLDS["high"]))
    if band == RiskBand.CRITICAL:
        return float(thresholds.get("critical", DEFAULT_THRESHOLDS["critical"]))
    # low has no stockout alert; edge treated as 0
    return 0.0


def parse_thresholds(raw: dict[str, object] | None) -> dict[str, float]:
    values = dict(DEFAULT_THRESHOLDS)
    if not isinstance(raw, dict):
        return values
    for key in ("medium", "high", "critical", "resolve_hysteresis"):
        item = raw.get(key)
        if isinstance(item, (int, float)):
            values[key] = float(item)
        elif isinstance(item, str):
            try:
                values[key] = float(item)
            except ValueError:
                continue
    return values


def should_auto_resolve_stockout(
    *,
    probability: float,
    triggering_band: RiskBand,
    thresholds: dict[str, float],
) -> bool:
    hysteresis = float(thresholds.get("resolve_hysteresis", DEFAULT_HYSTERESIS))
    edge = lower_edge(triggering_band, thresholds)
    return probability <= edge - hysteresis


def dedupe_key(product_id: object, alert_type: object) -> str:
    return f"{product_id}:{alert_type}"
