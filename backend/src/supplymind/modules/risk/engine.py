"""Assemble a baseline risk assessment from RiskInputs."""

from __future__ import annotations

from datetime import datetime

from supplymind.modules.risk.arrival import arrival_distribution
from supplymind.modules.risk.confidence import confidence_components
from supplymind.modules.risk.constants import ENGINE_VERSION, MIN_DEMAND_DAYS
from supplymind.modules.risk.demand import estimate_demand
from supplymind.modules.risk.hashing import inputs_hash
from supplymind.modules.risk.probability import risk_band_for, stockout_probability
from supplymind.modules.risk.types import AssessmentResult, RiskInputs


def assess(inputs: RiskInputs, *, now: datetime) -> AssessmentResult:
    digest = inputs_hash(inputs)
    demand = estimate_demand(
        as_of=inputs.as_of,
        sales=inputs.sales,
        coverage=inputs.coverage,
    )
    flags: list[str] = []
    n_vendor = len(inputs.delivered_orders)
    confidence_score, confidence_level, quality = confidence_components(
        covered_days=demand.covered_days,
        intermittent=demand.intermittent,
        n_vendor=n_vendor,
        coverage=inputs.coverage,
        as_of=inputs.as_of,
        last_stock_adjustment_at=inputs.last_stock_adjustment_at,
        now=now,
    )

    evidence: dict[str, object] = {
        "demand_status": demand.status,
        "covered_days": demand.covered_days,
        "zero_fraction": demand.zero_fraction,
        "lookback_applied": True,
        "seasonality_multiplier": inputs.seasonality_multiplier,
        "primary_vendor_id": (
            None if inputs.primary_vendor_id is None else str(inputs.primary_vendor_id)
        ),
    }

    reorder_hit = inputs.stock <= inputs.reorder_threshold
    if reorder_hit:
        flags.append("reorder_point_reached")

    contributions: dict[str, object] = {
        "method": "baseline_v1_no_shapley",
        "stock_position": None,
        "vendor_reliability": None,
        "seasonality": None,
        "fx_rate": None,
        "note": "Causal Shapley contributions are Stage 10; vendor history only shapes A.",
    }

    if inputs.primary_vendor_id is None:
        flags.append("missing_primary_vendor")
        evidence["arrival"] = {"error": "missing_primary_vendor"}
        provisional_cover = (
            _days_of_cover(float(inputs.stock), demand.mean * inputs.seasonality_multiplier)
            if demand.covered_days and demand.mean > 0
            else None
        )
        return AssessmentResult(
            engine_version=ENGINE_VERSION,
            computed_at=now,
            product_id=inputs.product_id,
            workspace_id=inputs.workspace_id,
            result_status="insufficient_evidence",
            stock=inputs.stock,
            demand_mean=demand.mean if demand.covered_days else None,
            demand_std=demand.std if demand.covered_days else None,
            demand_pattern="intermittent" if demand.intermittent else "regular",
            days_of_cover=provisional_cover,
            expected_arrival_days=None,
            expected_shortfall_days=None,
            stockout_probability=None,
            risk_band=None,
            confidence=confidence_level,
            confidence_score=confidence_score,
            arrival_pmf={},
            evidence=evidence,
            contributions=contributions,
            data_quality=quality,
            flags=flags,
            inputs_hash=digest,
            reorder_point_reached=reorder_hit,
        )

    arrival, arrival_meta = arrival_distribution(
        as_of=inputs.as_of,
        open_orders=inputs.open_orders,
        delivered_orders=inputs.delivered_orders,
        typical_lead_time_days=inputs.typical_lead_time_days,
    )
    evidence["arrival"] = arrival_meta
    if arrival is None:
        flags.append("missing_lead_time")
        return AssessmentResult(
            engine_version=ENGINE_VERSION,
            computed_at=now,
            product_id=inputs.product_id,
            workspace_id=inputs.workspace_id,
            result_status="insufficient_evidence",
            stock=inputs.stock,
            demand_mean=demand.mean if demand.covered_days else None,
            demand_std=demand.std if demand.covered_days else None,
            demand_pattern="intermittent" if demand.intermittent else "regular",
            days_of_cover=None,
            expected_arrival_days=None,
            expected_shortfall_days=None,
            stockout_probability=None,
            risk_band=None,
            confidence=confidence_level,
            confidence_score=confidence_score,
            arrival_pmf={},
            evidence=evidence,
            contributions=contributions,
            data_quality=quality,
            flags=flags,
            inputs_hash=digest,
            reorder_point_reached=reorder_hit,
        )

    d_m = demand.mean * inputs.seasonality_multiplier
    days_cover = _days_of_cover(float(inputs.stock), d_m) if demand.covered_days else None
    expected_a = arrival.expectation()
    shortfall = None
    if days_cover is not None:
        shortfall = max(0.0, expected_a - days_cover)

    arrival_pmf = {str(day): weight for day, weight in arrival.weights.items()}

    if demand.covered_days < MIN_DEMAND_DAYS:
        flags.append("insufficient_sales_history")
        if demand.covered_days > 0 and days_cover is not None:
            flags.append("provisional_days_of_cover")
        return AssessmentResult(
            engine_version=ENGINE_VERSION,
            computed_at=now,
            product_id=inputs.product_id,
            workspace_id=inputs.workspace_id,
            result_status="insufficient_evidence",
            stock=inputs.stock,
            demand_mean=demand.mean if demand.covered_days else None,
            demand_std=demand.std if demand.covered_days else None,
            demand_pattern="intermittent" if demand.intermittent else "regular",
            days_of_cover=days_cover,
            expected_arrival_days=expected_a,
            expected_shortfall_days=shortfall,
            stockout_probability=None,
            risk_band=None,
            confidence=confidence_level,
            confidence_score=confidence_score,
            arrival_pmf=arrival_pmf,
            evidence=evidence,
            contributions=contributions,
            data_quality=quality,
            flags=flags,
            inputs_hash=digest,
            reorder_point_reached=reorder_hit,
        )

    if d_m == 0.0:
        flags.append("zero_demand_infinite_cover")
        probability = 0.0
        band = "low"
        days_cover = None
        shortfall = None
    else:
        probability = stockout_probability(
            stock=float(inputs.stock),
            demand_mean=d_m,
            demand_std=demand.std * inputs.seasonality_multiplier,
            arrival=arrival,
        )
        band = risk_band_for(probability, inputs.alert_thresholds)

    contributions["stock_position"] = probability

    if demand.intermittent:
        flags.append("intermittent_demand")
    if inputs.coverage is not None:
        lag = (inputs.as_of - inputs.coverage.covered_to).days
        if lag > 21:
            flags.append("stale_sales_coverage")
        elif lag > 7:
            flags.append("aging_sales_coverage")

    return AssessmentResult(
        engine_version=ENGINE_VERSION,
        computed_at=now,
        product_id=inputs.product_id,
        workspace_id=inputs.workspace_id,
        result_status="ok",
        stock=inputs.stock,
        demand_mean=demand.mean,
        demand_std=demand.std,
        demand_pattern="intermittent" if demand.intermittent else "regular",
        days_of_cover=days_cover,
        expected_arrival_days=expected_a,
        expected_shortfall_days=shortfall,
        stockout_probability=probability,
        risk_band=band,
        confidence=confidence_level,
        confidence_score=confidence_score,
        arrival_pmf=arrival_pmf,
        evidence=evidence,
        contributions=contributions,
        data_quality=quality,
        flags=flags,
        inputs_hash=digest,
        reorder_point_reached=reorder_hit,
    )


def _days_of_cover(stock: float, demand_mean: float) -> float | None:
    if demand_mean <= 0.0:
        return None
    return stock / demand_mean
