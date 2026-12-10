"""Causal factor resolution and exact Shapley contributions (Section 11)."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import factorial

from supplymind.modules.risk.arrival import arrival_distribution, shift_pmf
from supplymind.modules.risk.constants import (
    DAG_VERSION,
    SEASONALITY_SHRINK_K,
    VENDOR_EVIDENCE_MIN,
)
from supplymind.modules.risk.probability import stockout_probability
from supplymind.modules.risk.types import DiscretePmf, RiskInputs
from supplymind.modules.signals.seasonality import events_overlapping
from supplymind.modules.signals.uplift import combine_seasonality_multiplier

FactorId = str  # seasonality | vendor_reliability | fx_rate


@dataclass(frozen=True, slots=True)
class FactorState:
    factor_id: FactorId
    enabled: bool
    quantifiable: bool
    evidence_tier: str
    value: float
    neutral: float
    reason: str | None = None
    details: dict[str, object] | None = None


@dataclass(frozen=True, slots=True)
class CausalContext:
    factors: tuple[FactorState, ...]
    seasonality_multiplier_actual: float
    vendor_delay_mode: str  # empirical | on_time
    fx_delay_days: float

    def by_id(self) -> dict[str, FactorState]:
        return {factor.factor_id: factor for factor in self.factors}


def resolve_causal_context(inputs: RiskInputs) -> CausalContext:
    enabled = set(inputs.enabled_risk_factors)
    factors: list[FactorState] = []

    # Seasonality
    if "seasonality" in enabled:
        # Forecast window: as_of through a conservative horizon (look ahead ~ lead + 14).
        typical = inputs.typical_lead_time_days or 14
        from datetime import timedelta

        window_end = inputs.as_of + timedelta(days=max(typical, 14) + 14)
        overlapping = events_overlapping(
            inputs.as_of,
            window_end,
            include_unverified=True,
            region="NG",
        )
        # Prefer verified events for uplift; unverified still listed but uplift unknown.
        verified = [event for event in overlapping if not event.needs_verification]
        uplift = combine_seasonality_multiplier(
            verified,
            sales=inputs.seasonality_sales,
            coverage=inputs.coverage,
            shrink_k=SEASONALITY_SHRINK_K,
        )
        quantifiable = uplift.evidence_tier == "data_estimated"
        factors.append(
            FactorState(
                factor_id="seasonality",
                enabled=True,
                quantifiable=quantifiable,
                evidence_tier=(
                    "insufficient"
                    if uplift.evidence_tier in {"insufficient", "not_applicable"}
                    else uplift.evidence_tier
                ),
                value=uplift.multiplier if quantifiable else 1.0,
                neutral=1.0,
                reason=uplift.reason,
                details={
                    "overlapping": [
                        {
                            "code": event.code,
                            "starts_on": event.starts_on.isoformat(),
                            "ends_on": event.ends_on.isoformat(),
                            "needs_verification": event.needs_verification,
                        }
                        for event in overlapping
                    ],
                    "estimates": [
                        {
                            "code": item.code,
                            "multiplier": item.multiplier,
                            "evidence_tier": item.evidence_tier,
                            "n_prior": item.n_prior,
                            "reason": item.reason,
                        }
                        for item in uplift.events
                    ],
                },
            )
        )
        m_actual = uplift.multiplier if quantifiable else 1.0
    else:
        m_actual = 1.0
        factors.append(
            FactorState(
                factor_id="seasonality",
                enabled=False,
                quantifiable=False,
                evidence_tier="insufficient",
                value=1.0,
                neutral=1.0,
                reason="disabled",
            )
        )

    # Vendor reliability
    n_vendor = len(inputs.delivered_orders)
    if "vendor_reliability" in enabled:
        if n_vendor >= VENDOR_EVIDENCE_MIN:
            factors.append(
                FactorState(
                    factor_id="vendor_reliability",
                    enabled=True,
                    quantifiable=True,
                    evidence_tier="data_estimated",
                    value=1.0,  # marker: use empirical lateness distribution
                    neutral=0.0,
                    details={"n_vendor": n_vendor},
                )
            )
            vendor_mode = "empirical"
        else:
            factors.append(
                FactorState(
                    factor_id="vendor_reliability",
                    enabled=True,
                    quantifiable=False,
                    evidence_tier="insufficient",
                    value=0.0,
                    neutral=0.0,
                    reason="fewer_than_min_deliveries",
                    details={"n_vendor": n_vendor},
                )
            )
            vendor_mode = "on_time"
    else:
        factors.append(
            FactorState(
                factor_id="vendor_reliability",
                enabled=False,
                quantifiable=False,
                evidence_tier="insufficient",
                value=0.0,
                neutral=0.0,
                reason="disabled",
                details={"n_vendor": n_vendor},
            )
        )
        vendor_mode = "on_time"

    # FX
    fx_delay = 0.0
    if "fx_rate" in enabled:
        fx = inputs.fx_delay
        if fx is None:
            factors.append(
                FactorState(
                    factor_id="fx_rate",
                    enabled=True,
                    quantifiable=False,
                    evidence_tier="insufficient",
                    value=0.0,
                    neutral=0.0,
                    reason="fx_unavailable",
                )
            )
        elif not fx.included:
            factors.append(
                FactorState(
                    factor_id="fx_rate",
                    enabled=True,
                    quantifiable=False,
                    evidence_tier=fx.beta_tier if fx.beta_tier else "insufficient",
                    value=0.0,
                    neutral=0.0,
                    reason=fx.reason,
                    details={
                        "imports_goods": inputs.imports_goods,
                        "delta_fx_days": fx.delta_fx_days,
                        "beta": fx.beta,
                        "beta_tier": fx.beta_tier,
                        "depreciation": None
                        if fx.depreciation is None
                        else {
                            "delta_30": fx.depreciation.delta_30,
                            "stale": fx.depreciation.stale,
                            "rate_type": fx.depreciation.rate_type,
                            "reason": fx.depreciation.reason,
                        },
                    },
                )
            )
        else:
            fx_delay = fx.delta_fx_days
            factors.append(
                FactorState(
                    factor_id="fx_rate",
                    enabled=True,
                    quantifiable=True,
                    evidence_tier=fx.beta_tier,
                    value=fx_delay,
                    neutral=0.0,
                    details={
                        "imports_goods": inputs.imports_goods,
                        "delta_fx_days": fx.delta_fx_days,
                        "beta": fx.beta,
                        "beta_tier": fx.beta_tier,
                        "depreciation": None
                        if fx.depreciation is None
                        else {
                            "delta_30": fx.depreciation.delta_30,
                            "stale": fx.depreciation.stale,
                            "rate_type": fx.depreciation.rate_type,
                        },
                    },
                )
            )
    else:
        factors.append(
            FactorState(
                factor_id="fx_rate",
                enabled=False,
                quantifiable=False,
                evidence_tier="insufficient",
                value=0.0,
                neutral=0.0,
                reason="disabled",
            )
        )

    return CausalContext(
        factors=tuple(factors),
        seasonality_multiplier_actual=m_actual,
        vendor_delay_mode=vendor_mode,
        fx_delay_days=fx_delay,
    )


def build_arrival_for_subset(
    inputs: RiskInputs,
    ctx: CausalContext,
    active: set[str],
) -> DiscretePmf | None:
    use_empirical = (
        "vendor_reliability" in active
        and ctx.by_id()["vendor_reliability"].quantifiable
        and ctx.vendor_delay_mode == "empirical"
    )
    typical = inputs.typical_lead_time_days
    arrival, _meta = arrival_distribution(
        as_of=inputs.as_of,
        open_orders=inputs.open_orders,
        delivered_orders=inputs.delivered_orders,
        typical_lead_time_days=typical,
        force_on_time=not use_empirical,
    )
    if arrival is None:
        return None
    fx_days = 0.0
    if "fx_rate" in active and ctx.by_id()["fx_rate"].quantifiable:
        fx_days = ctx.fx_delay_days
    shift = int(round(fx_days))
    if shift:
        return shift_pmf(arrival, shift)
    return arrival


def risk_for_subset(
    inputs: RiskInputs,
    ctx: CausalContext,
    active: set[str],
    *,
    demand_mean: float,
    demand_std: float,
    stock: float,
) -> float:
    m = 1.0
    if "seasonality" in active and ctx.by_id()["seasonality"].quantifiable:
        m = ctx.seasonality_multiplier_actual
    d_m = demand_mean * m
    if d_m == 0.0:
        return 0.0
    arrival = build_arrival_for_subset(inputs, ctx, active)
    if arrival is None:
        return 0.0
    return stockout_probability(
        stock=stock,
        demand_mean=d_m,
        demand_std=demand_std * m,
        arrival=arrival,
    )


def exact_shapley(
    inputs: RiskInputs,
    ctx: CausalContext,
    *,
    demand_mean: float,
    demand_std: float,
    stock: float,
) -> dict[str, object]:
    quantifiable = [
        factor.factor_id for factor in ctx.factors if factor.enabled and factor.quantifiable
    ]

    def risk_fn(active: set[str]) -> float:
        return risk_for_subset(
            inputs,
            ctx,
            active,
            demand_mean=demand_mean,
            demand_std=demand_std,
            stock=stock,
        )

    empty_risk = risk_fn(set())
    all_risk = risk_fn(set(quantifiable))
    contributions: dict[str, float] = {fid: 0.0 for fid in quantifiable}
    n = len(quantifiable)
    if n == 0:
        return {
            "method": "exact_shapley",
            "dag_version": DAG_VERSION,
            "stock_position": empty_risk,
            "seasonality": None,
            "vendor_reliability": None,
            "fx_rate": None,
            "risk_all": all_risk,
            "quantifiable_factors": [],
            "excluded": [
                {
                    "id": factor.factor_id,
                    "reason": factor.reason,
                    "evidence_tier": factor.evidence_tier,
                    "enabled": factor.enabled,
                }
                for factor in ctx.factors
                if not (factor.enabled and factor.quantifiable)
            ],
            "shares_presented": False,
        }

    for factor_id in quantifiable:
        others = [fid for fid in quantifiable if fid != factor_id]
        total = 0.0
        for r in range(len(others) + 1):
            for subset in combinations(others, r):
                active = set(subset)
                without = risk_fn(active)
                with_i = risk_fn(active | {factor_id})
                # Weight = |S|!(n-|S|-1)! / n!
                weight = factorial(len(active)) * factorial(n - len(active) - 1) / factorial(n)
                total += weight * (with_i - without)
        contributions[factor_id] = total

    # Reconciliation: risk(∅) + Σ φ = risk(all)
    recon = empty_risk + sum(contributions.values())
    shares: dict[str, float | None] = {}
    present_shares = all_risk >= 0.05
    for fid, value in contributions.items():
        if present_shares and all_risk > 0:
            shares[fid] = value / all_risk
        else:
            shares[fid] = None

    result: dict[str, object] = {
        "method": "exact_shapley",
        "dag_version": DAG_VERSION,
        "stock_position": empty_risk,
        "risk_all": all_risk,
        "reconciliation": recon,
        "quantifiable_factors": quantifiable,
        "shares_presented": present_shares,
        "excluded": [
            {
                "id": factor.factor_id,
                "reason": factor.reason,
                "evidence_tier": factor.evidence_tier,
                "enabled": factor.enabled,
            }
            for factor in ctx.factors
            if not (factor.enabled and factor.quantifiable)
        ],
        "factor_evidence": {
            factor.factor_id: {
                "evidence_tier": factor.evidence_tier,
                "enabled": factor.enabled,
                "quantifiable": factor.quantifiable,
                "value": factor.value,
                "reason": factor.reason,
                "details": factor.details,
            }
            for factor in ctx.factors
        },
    }
    for fid in ("seasonality", "vendor_reliability", "fx_rate"):
        if fid in contributions:
            result[fid] = {
                "contribution": contributions[fid],
                "share": shares.get(fid),
                "evidence_tier": ctx.by_id()[fid].evidence_tier,
            }
        else:
            result[fid] = None
    return result
