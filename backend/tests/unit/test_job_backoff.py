"""Retry delay calculations."""

from __future__ import annotations

from datetime import timedelta

from supplymind.modules.jobs.backoff import retry_delay


def test_retry_delay_doubles_until_cap() -> None:
    assert retry_delay(attempts=1, base_seconds=5, max_seconds=100) == timedelta(seconds=5)
    assert retry_delay(attempts=2, base_seconds=5, max_seconds=100) == timedelta(seconds=10)
    assert retry_delay(attempts=3, base_seconds=5, max_seconds=100) == timedelta(seconds=20)
    assert retry_delay(attempts=10, base_seconds=5, max_seconds=30) == timedelta(seconds=30)
