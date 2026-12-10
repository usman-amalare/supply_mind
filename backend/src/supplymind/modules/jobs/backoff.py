"""Exponential backoff for job retries."""

from __future__ import annotations

from datetime import timedelta


def retry_delay(
    *,
    attempts: int,
    base_seconds: float,
    max_seconds: float,
) -> timedelta:
    """Return delay after the given attempt count (1-based after a failure)."""
    if attempts < 1:
        attempts = 1
    delay = base_seconds * (2 ** (attempts - 1))
    return timedelta(seconds=min(delay, max_seconds))
