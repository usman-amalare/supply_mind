"""Section 10.6 confidence score."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from supplymind.modules.risk.constants import (
    FRESHNESS_GOOD_DAYS,
    FRESHNESS_OK_DAYS,
    MIN_DEMAND_DAYS,
    STOCK_RECENCY_DAYS,
    VENDOR_EVIDENCE_MIN,
    VENDOR_EVIDENCE_STRONG,
)
from supplymind.modules.risk.types import CoverageWindow


def confidence_components(
    *,
    covered_days: int,
    intermittent: bool,
    n_vendor: int,
    coverage: CoverageWindow | None,
    as_of: date,
    last_stock_adjustment_at: datetime | None,
    now: datetime,
) -> tuple[int, str, dict[str, object]]:
    if covered_days >= 56:
        sales_pts = 30
    elif covered_days >= 28:
        sales_pts = 20
    elif covered_days >= MIN_DEMAND_DAYS:
        sales_pts = 10
    else:
        sales_pts = 0

    regularity_pts = 0 if intermittent else 15

    if n_vendor >= VENDOR_EVIDENCE_STRONG:
        vendor_pts = 25
    elif n_vendor >= VENDOR_EVIDENCE_MIN:
        vendor_pts = 15
    else:
        vendor_pts = 0

    if coverage is None:
        freshness_pts = 0
        coverage_lag_days: int | None = None
    else:
        lag = (as_of - coverage.covered_to).days
        coverage_lag_days = lag
        if lag <= FRESHNESS_GOOD_DAYS:
            freshness_pts = 20
        elif lag <= FRESHNESS_OK_DAYS:
            freshness_pts = 10
        else:
            freshness_pts = 0

    if last_stock_adjustment_at is None:
        stock_pts = 0
        stock_age_days: int | None = None
    else:
        age = (now - last_stock_adjustment_at).days
        stock_age_days = age
        stock_pts = 10 if age <= STOCK_RECENCY_DAYS else 0

    score = sales_pts + regularity_pts + vendor_pts + freshness_pts + stock_pts
    capped = False
    if n_vendor < VENDOR_EVIDENCE_MIN and score >= 70:
        # Cap at medium (69) when vendor evidence is weak.
        score = 69
        capped = True

    if score < 40:
        level = "low"
    elif score < 70:
        level = "medium"
    else:
        level = "high"

    quality: dict[str, object] = {
        "score": score,
        "level": level,
        "components": {
            "covered_sales_days": sales_pts,
            "demand_regularity": regularity_pts,
            "vendor_lead_time_evidence": vendor_pts,
            "data_freshness": freshness_pts,
            "stock_count_recency": stock_pts,
        },
        "covered_days": covered_days,
        "n_vendor": n_vendor,
        "coverage_lag_days": coverage_lag_days,
        "stock_age_days": stock_age_days,
        "vendor_confidence_capped": capped,
        "insufficient_demand_evidence": covered_days < MIN_DEMAND_DAYS,
    }
    return score, level, quality


def as_of_datetime(as_of: date, now: datetime) -> datetime:
    """Combine as_of date with clock timezone for age math when needed."""
    return datetime(as_of.year, as_of.month, as_of.day, tzinfo=now.tzinfo) + timedelta(days=0)
