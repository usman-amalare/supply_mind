"""Pure alert threshold / hysteresis helpers."""

from __future__ import annotations

from supplymind.db.enums import RiskBand
from supplymind.modules.alerts.thresholds import (
    is_higher_severity,
    lower_edge,
    qualifies_stockout,
    should_auto_resolve_stockout,
)


def test_qualifies_medium_and_above() -> None:
    assert qualifies_stockout(RiskBand.LOW) is False
    assert qualifies_stockout(None) is False
    assert qualifies_stockout(RiskBand.MEDIUM) is True
    assert qualifies_stockout(RiskBand.CRITICAL) is True


def test_severity_ordering() -> None:
    assert is_higher_severity(RiskBand.HIGH, RiskBand.MEDIUM) is True
    assert is_higher_severity(RiskBand.MEDIUM, RiskBand.HIGH) is False
    assert is_higher_severity(RiskBand.CRITICAL, RiskBand.CRITICAL) is False


def test_hysteresis_boundary() -> None:
    thresholds = {"medium": 0.25, "high": 0.50, "critical": 0.80, "resolve_hysteresis": 0.05}
    # Opened at high → edge 0.50 → resolve when P <= 0.45
    assert should_auto_resolve_stockout(
        probability=0.45, triggering_band=RiskBand.HIGH, thresholds=thresholds
    )
    assert not should_auto_resolve_stockout(
        probability=0.46, triggering_band=RiskBand.HIGH, thresholds=thresholds
    )
    assert lower_edge(RiskBand.MEDIUM, thresholds) == 0.25
