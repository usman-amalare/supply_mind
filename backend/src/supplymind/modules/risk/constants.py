"""Risk engine constants from Sections 10–11 / docs/RISK_ENGINE.md."""

from __future__ import annotations

ENGINE_VERSION = "causal-1.0.0"
DAG_VERSION = "causal-dag-v1"
LOOKBACK_DAYS = 56
HALF_LIFE_DAYS = 14
MIN_DEMAND_DAYS = 14
VENDOR_EVIDENCE_MIN = 5
VENDOR_EVIDENCE_STRONG = 10
INTERMITTENT_ZERO_FRACTION = 0.70
SAFETY_DAYS = 3
FRESHNESS_GOOD_DAYS = 7
FRESHNESS_OK_DAYS = 21
STOCK_RECENCY_DAYS = 14
SEASONALITY_SHRINK_K = 2.0
# Sales history retained for seasonality uplift beyond the demand lookback.
SEASONALITY_HISTORY_DAYS = 800
