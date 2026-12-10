"""Assemble a risk assessment from RiskInputs (baseline + causal Shapley)."""

from __future__ import annotations

from datetime import datetime

from supplymind.modules.risk.arrival import arrival_distribution
from supplymind.modules.risk.causal import exact_shapley, resolve_causal_context, risk_for_subset
from supplymind.modules.risk.confidence import confidence_components
from supplymind.modules.risk.constants import DAG_VERSION, ENGINE_VERSION, MIN_DEMAND_DAYS
from supplymind.modules.risk.demand import estimate_demand
from supplymind.modules.risk.hashing import inputs_hash
from supplymind.modules.risk.probability import risk_band_for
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

    ctx = resolve_causal_context(inputs)
    m = ctx.seasonality_multiplier_actual

    evidence: dict[str, object] = {
        "demand_status": demand.status,
        "covered_days": demand.covered_days,
        "zero_fraction": demand.zero_fraction,
        "lookback_applied": True,
        "seasonality_multiplier": m,
        "dag_version": DAG_VERSION,
        "enabled_risk_factors": list(inputs.enabled_risk_factors),
        "primary_vendor_id": (
            None if inputs.primary_vendor_id is None else str(inputs.primary_vendor_id)
        ),
        "factor_states": {
            factor.factor_id: {
                "enabled": factor.enabled,
                "quantifiable": factor.quantifiable,
                "evidence_tier": factor.evidence_tier,
                "value": factor.value,
                "reason": factor.reason,
                "details": factor.details,
            }
            for factor in ctx.factors
        },
    }

    reorder_hit = inputs.stock <= inputs.reorder_threshold
    if reorder_hit:
        flags.append("reorder_point_reached")

    contributions: dict[str, object] = {
        "method": "exact_shapley",
        "dag_version": DAG_VERSION,
        "stock_position": None,
        "vendor_reliability": None,
        "seasonality": None,
        "fx_rate": None,
    }

    if inputs.primary_vendor_id is None:
        flags.append("missing_primary_vendor")
        evidence["arrival"] = {"error": "missing_primary_vendor"}
        provisional_cover = (
            _days_of_cover(float(inputs.stock), demand.mean * m)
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

    active = {factor.factor_id for factor in ctx.factors if factor.enabled and factor.quantifiable}
    # Full-model arrival for evidence / expected arrival display.
    use_empirical = "vendor_reliability" in active and ctx.vendor_delay_mode == "empirical"
    arrival, arrival_meta = arrival_distribution(
        as_of=inputs.as_of,
        open_orders=inputs.open_orders,
        delivered_orders=inputs.delivered_orders,
        typical_lead_time_days=inputs.typical_lead_time_days,
        force_on_time=not use_empirical,
    )
    if arrival is not None and "fx_rate" in active and ctx.fx_delay_days:
        from supplymind.modules.risk.arrival import shift_pmf

        arrival = shift_pmf(arrival, int(round(ctx.fx_delay_days)))
        arrival_meta = dict(arrival_meta)
        arrival_meta["fx_delay_days"] = ctx.fx_delay_days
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

    d_m = demand.mean * m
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
        probability = risk_for_subset(
            inputs,
            ctx,
            active,
            demand_mean=demand.mean,
            demand_std=demand.std,
            stock=float(inputs.stock),
        )
        band = risk_band_for(probability, inputs.alert_thresholds)

    contributions = exact_shapley(
        inputs,
        ctx,
        demand_mean=demand.mean,
        demand_std=demand.std,
        stock=float(inputs.stock),
    )

    if demand.intermittent:
        flags.append("intermittent_demand")
    if inputs.coverage is not None:
        lag = (inputs.as_of - inputs.coverage.covered_to).days
        if lag > 21:
            flags.append("stale_sales_coverage")
        elif lag > 7:
            flags.append("aging_sales_coverage")
    for factor in ctx.factors:
        if factor.enabled and not factor.quantifiable and factor.reason:
            flags.append(f"factor_excluded:{factor.factor_id}:{factor.reason}")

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
