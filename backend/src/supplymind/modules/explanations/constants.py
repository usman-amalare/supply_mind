"""Explanation contract constants from master-prompt Section 12."""

from __future__ import annotations

SCHEMA_VERSION = 1
PROMPT_VERSION = "explanation-prompt-v1"

ALLOWED_ACTIONS = frozenset(
    {
        "order_earlier",
        "check_backup_vendor",
        "review_stock_count",
        "monitor",
    }
)

FACTOR_IDS = frozenset(
    {
        "stock_position",
        "vendor_reliability",
        "seasonality",
        "fx_rate",
    }
)

# Phrases that imply autonomous purchasing — reject in recommended_action.text.
PROHIBITED_PURCHASE_PHRASES = (
    "automatically purchase",
    "auto-purchase",
    "auto purchase",
    "place the order now without",
    "buy without approval",
    "send purchase order automatically",
)
