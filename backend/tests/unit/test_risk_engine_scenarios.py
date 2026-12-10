"""≥20 hand-checked baseline risk scenarios (pure engine, no database)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from supplymind.modules.risk.demand import estimate_demand
from supplymind.modules.risk.engine import assess
from supplymind.modules.risk.probability import stockout_probability
from supplymind.modules.risk.types import (
    CoverageWindow,
    DailySalePoint,
    DeliveredOrderObservation,
    DiscretePmf,
    OpenOrderObservation,
    RiskInputs,
)
from tests.unit.oracle_risk import oracle_ewma_mean, oracle_stockout

AS_OF = date(2026, 6, 30)
NOW = datetime(2026, 6, 30, 12, 0, tzinfo=UTC)
WS = uuid4()
PRODUCT = uuid4()
VENDOR = uuid4()
THRESHOLDS = {"medium": 0.25, "high": 0.50, "critical": 0.80}


def _coverage(days: int, *, end: date = AS_OF) -> CoverageWindow:
    return CoverageWindow(covered_from=end - timedelta(days=days - 1), covered_to=end)


def _flat_sales(qty: float, days: int, *, end: date = AS_OF) -> tuple[DailySalePoint, ...]:
    return tuple(
        DailySalePoint(day=end - timedelta(days=offset), quantity=Decimal(str(qty)))
        for offset in range(days)
    )


def _inputs(
    *,
    stock: str,
    sales: tuple[DailySalePoint, ...],
    coverage: CoverageWindow | None,
    lead: int | None = 7,
    vendor: bool = True,
    delivered: tuple[DeliveredOrderObservation, ...] = (),
    open_orders: tuple[OpenOrderObservation, ...] = (),
    reorder: str = "0",
    last_adj: datetime | None = NOW,
    enabled_risk_factors: tuple[str, ...] = (),
) -> RiskInputs:
    return RiskInputs(
        product_id=PRODUCT,
        workspace_id=WS,
        as_of=AS_OF,
        stock=Decimal(stock),
        reorder_threshold=Decimal(reorder),
        sales=sales,
        coverage=coverage,
        primary_vendor_id=VENDOR if vendor else None,
        typical_lead_time_days=lead if vendor else None,
        delivered_orders=delivered,
        open_orders=open_orders,
        last_stock_adjustment_at=last_adj,
        alert_thresholds=THRESHOLDS,
        enabled_risk_factors=enabled_risk_factors,
        seasonality_multiplier=1.0,
    )


def test_high_stock_low_demand_near_zero_probability() -> None:
    sales = _flat_sales(2, 56)
    result = assess(_inputs(stock="500", sales=sales, coverage=_coverage(56), lead=10), now=NOW)
    assert result.result_status == "ok"
    assert result.stockout_probability is not None
    assert result.stockout_probability < 0.01
    assert result.risk_band == "low"
    assert result.days_of_cover is not None
    assert result.days_of_cover == pytest.approx(250.0)


def test_low_stock_high_demand_high_probability() -> None:
    sales = _flat_sales(20, 56)
    result = assess(_inputs(stock="30", sales=sales, coverage=_coverage(56), lead=10), now=NOW)
    assert result.stockout_probability is not None
    assert result.stockout_probability > 0.8
    assert result.risk_band == "critical"


def test_cover_shorter_than_lead_time_step() -> None:
    # σ=0 flat series: S=40, d=10, A=5 → μ=50 ≥ 40 → P=1
    sales = _flat_sales(10, 56)
    result = assess(_inputs(stock="40", sales=sales, coverage=_coverage(56), lead=5), now=NOW)
    assert result.demand_std == pytest.approx(0.0)
    assert result.stockout_probability == pytest.approx(1.0)
    assert result.expected_shortfall_days == pytest.approx(1.0)


def test_cover_longer_than_lead_time_step() -> None:
    sales = _flat_sales(10, 56)
    result = assess(_inputs(stock="100", sales=sales, coverage=_coverage(56), lead=5), now=NOW)
    assert result.stockout_probability == pytest.approx(0.0)
    assert result.days_of_cover == pytest.approx(10.0)
    assert result.expected_shortfall_days == pytest.approx(0.0)


def test_zero_sales_with_adequate_coverage() -> None:
    sales = _flat_sales(0, 56)
    result = assess(_inputs(stock="12", sales=sales, coverage=_coverage(56), lead=7), now=NOW)
    assert result.stockout_probability == pytest.approx(0.0)
    assert result.risk_band == "low"
    assert result.days_of_cover is None
    assert "zero_demand_infinite_cover" in result.flags


def test_insufficient_sales_history_no_probability() -> None:
    sales = _flat_sales(5, 10)
    result = assess(_inputs(stock="20", sales=sales, coverage=_coverage(10), lead=7), now=NOW)
    assert result.result_status == "insufficient_evidence"
    assert result.stockout_probability is None
    assert result.risk_band is None
    assert "provisional_days_of_cover" in result.flags
    assert result.days_of_cover == pytest.approx(4.0)


def test_missing_vendor() -> None:
    sales = _flat_sales(3, 56)
    result = assess(
        _inputs(stock="30", sales=sales, coverage=_coverage(56), vendor=False),
        now=NOW,
    )
    assert result.result_status == "insufficient_evidence"
    assert result.stockout_probability is None
    assert "missing_primary_vendor" in result.flags


def test_missing_lead_time_via_empty_typical_and_no_history() -> None:
    sales = _flat_sales(3, 56)
    inputs = RiskInputs(
        product_id=PRODUCT,
        workspace_id=WS,
        as_of=AS_OF,
        stock=Decimal("30"),
        reorder_threshold=Decimal("0"),
        sales=sales,
        coverage=_coverage(56),
        primary_vendor_id=VENDOR,
        typical_lead_time_days=None,
        delivered_orders=(),
        open_orders=(),
        last_stock_adjustment_at=NOW,
        alert_thresholds=THRESHOLDS,
        seasonality_multiplier=1.0,
    )
    result = assess(inputs, now=NOW)
    assert result.result_status == "insufficient_evidence"
    assert "missing_lead_time" in result.flags


def test_stale_sales_coverage_flag() -> None:
    end = AS_OF - timedelta(days=30)
    sales = _flat_sales(4, 56, end=end)
    result = assess(
        _inputs(stock="40", sales=sales, coverage=_coverage(56, end=end), lead=7),
        now=NOW,
    )
    assert "stale_sales_coverage" in result.flags
    assert result.data_quality["components"]["data_freshness"] == 0


def test_incomplete_sales_coverage_excludes_unknown_days() -> None:
    # Coverage only 20 days inside lookback → insufficient (<14? 20>=14 ok)
    # Build coverage of 20 days with qty 1
    sales = _flat_sales(1, 20)
    result = assess(_inputs(stock="10", sales=sales, coverage=_coverage(20), lead=5), now=NOW)
    assert result.demand_mean == pytest.approx(1.0)
    assert result.result_status == "ok"


def test_coverage_gap_days_are_not_zero_filled() -> None:
    # Only 5 covered days even if lookback is 56
    sales = _flat_sales(8, 5)
    demand = estimate_demand(as_of=AS_OF, sales=sales, coverage=_coverage(5))
    assert demand.covered_days == 5
    assert demand.status == "insufficient"


def test_zero_stock_immediate_exposure() -> None:
    sales = _flat_sales(5, 56)
    result = assess(_inputs(stock="0", sales=sales, coverage=_coverage(56), lead=7), now=NOW)
    assert result.stockout_probability == pytest.approx(1.0)
    assert result.days_of_cover == pytest.approx(0.0)


def test_reorder_point_flag() -> None:
    sales = _flat_sales(1, 56)
    result = assess(
        _inputs(stock="5", sales=sales, coverage=_coverage(56), lead=3, reorder="10"),
        now=NOW,
    )
    assert result.reorder_point_reached is True
    assert "reorder_point_reached" in result.flags


def test_vendor_performance_insufficient_uses_typical_lead() -> None:
    sales = _flat_sales(2, 56)
    delivered = tuple(
        DeliveredOrderObservation(
            order_date=AS_OF - timedelta(days=20),
            expected_date=AS_OF - timedelta(days=13),
            actual_delivery_date=AS_OF - timedelta(days=12),
        )
        for _ in range(3)
    )
    result = assess(
        _inputs(stock="40", sales=sales, coverage=_coverage(56), lead=9, delivered=delivered),
        now=NOW,
    )
    assert result.evidence["arrival"]["lead_source"] == "typical_lead_time_days"
    assert result.expected_arrival_days == pytest.approx(9.0)
    assert result.data_quality["vendor_confidence_capped"] is True or result.confidence_score <= 69


def test_vendor_empirical_lead_when_sufficient() -> None:
    sales = _flat_sales(2, 56)
    delivered = tuple(
        DeliveredOrderObservation(
            order_date=AS_OF - timedelta(days=30 + i),
            expected_date=AS_OF - timedelta(days=23 + i),
            actual_delivery_date=AS_OF - timedelta(days=20 + i),  # lead = 10
        )
        for i in range(5)
    )
    result = assess(
        _inputs(
            stock="40",
            sales=sales,
            coverage=_coverage(56),
            lead=99,
            delivered=delivered,
            enabled_risk_factors=("vendor_reliability",),
        ),
        now=NOW,
    )
    assert result.evidence["arrival"]["lead_source"] == "empirical"
    assert result.expected_arrival_days == pytest.approx(10.0)


def test_vendor_reliability_disabled_forces_typical_even_with_history() -> None:
    sales = _flat_sales(2, 56)
    delivered = tuple(
        DeliveredOrderObservation(
            order_date=AS_OF - timedelta(days=30 + i),
            expected_date=AS_OF - timedelta(days=23 + i),
            actual_delivery_date=AS_OF - timedelta(days=20 + i),
        )
        for i in range(5)
    )
    result = assess(
        _inputs(
            stock="40",
            sales=sales,
            coverage=_coverage(56),
            lead=9,
            delivered=delivered,
            enabled_risk_factors=(),
        ),
        now=NOW,
    )
    assert result.evidence["arrival"]["lead_source"] == "typical_lead_time_days"
    assert result.expected_arrival_days == pytest.approx(9.0)


def test_open_order_uses_expected_date() -> None:
    sales = _flat_sales(5, 56)
    open_orders = (
        OpenOrderObservation(
            expected_date=AS_OF + timedelta(days=4), qty_outstanding=Decimal("10")
        ),
    )
    result = assess(
        _inputs(
            stock="100",
            sales=sales,
            coverage=_coverage(56),
            lead=30,
            open_orders=open_orders,
        ),
        now=NOW,
    )
    assert result.evidence["arrival"]["mode"] == "open_order"
    assert result.expected_arrival_days == pytest.approx(4.0)


def test_normal_probability_matches_oracle() -> None:
    # Varying series so σ > 0
    sales = tuple(
        DailySalePoint(
            day=AS_OF - timedelta(days=i),
            quantity=Decimal("10") if i % 2 == 0 else Decimal("20"),
        )
        for i in range(56)
    )
    result = assess(_inputs(stock="100", sales=sales, coverage=_coverage(56), lead=7), now=NOW)
    assert result.stockout_probability is not None
    assert result.demand_mean is not None
    assert result.demand_std is not None
    expected = oracle_stockout(
        stock=100.0,
        demand_mean=result.demand_mean,
        demand_std=result.demand_std,
        arrival_weights={7: 1.0},
    )
    assert result.stockout_probability == pytest.approx(expected, abs=1e-9)


def test_ewma_matches_oracle_half_life() -> None:
    values = [float(i % 5) for i in range(56)]
    ages = list(range(56))
    # ages in series builder: age 0 is as_of (most recent). _flat builds offset 0 = as_of
    sales = tuple(
        DailySalePoint(day=AS_OF - timedelta(days=i), quantity=Decimal(str(values[i])))
        for i in range(56)
    )
    demand = estimate_demand(as_of=AS_OF, sales=sales, coverage=_coverage(56))
    # series order is chronological oldest→newest; ages from as_of
    chron_values = list(reversed(values))
    chron_ages = list(reversed(ages))
    expected = oracle_ewma_mean(chron_values, chron_ages, 14.0)
    assert demand.mean == pytest.approx(expected, abs=1e-9)


def test_step_function_when_sigma_zero() -> None:
    p = stockout_probability(
        stock=50,
        demand_mean=10,
        demand_std=0,
        arrival=DiscretePmf(weights={5: 1.0}),
    )
    assert p == 1.0
    p2 = stockout_probability(
        stock=51,
        demand_mean=10,
        demand_std=0,
        arrival=DiscretePmf(weights={5: 1.0}),
    )
    assert p2 == 0.0


def test_inputs_hash_stable_and_changes_with_stock() -> None:
    sales = _flat_sales(3, 56)
    a = assess(_inputs(stock="10", sales=sales, coverage=_coverage(56)), now=NOW)
    b = assess(_inputs(stock="10", sales=sales, coverage=_coverage(56)), now=NOW)
    c = assess(_inputs(stock="11", sales=sales, coverage=_coverage(56)), now=NOW)
    assert a.inputs_hash == b.inputs_hash
    assert a.inputs_hash != c.inputs_hash


def test_intermittent_demand_pattern() -> None:
    # 56 days mostly zeros with rare sales → intermittent
    sales = tuple(
        DailySalePoint(
            day=AS_OF - timedelta(days=i),
            quantity=Decimal("10") if i in {0, 20, 40} else Decimal("0"),
        )
        for i in range(56)
    )
    result = assess(_inputs(stock="5", sales=sales, coverage=_coverage(56), lead=5), now=NOW)
    assert result.demand_pattern == "intermittent"
    assert "intermittent_demand" in result.flags
    assert result.data_quality["components"]["demand_regularity"] == 0


def test_band_edges() -> None:
    from supplymind.modules.risk.probability import risk_band_for

    assert risk_band_for(0.24, THRESHOLDS) == "low"
    assert risk_band_for(0.25, THRESHOLDS) == "medium"
    assert risk_band_for(0.49, THRESHOLDS) == "medium"
    assert risk_band_for(0.50, THRESHOLDS) == "high"
    assert risk_band_for(0.79, THRESHOLDS) == "high"
    assert risk_band_for(0.80, THRESHOLDS) == "critical"
