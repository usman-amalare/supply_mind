"""Job execution errors. Permanent failures are not retried."""

from __future__ import annotations


class JobError(Exception):
    """Base job failure."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class PermanentJobError(JobError):
    """Validation or authorization failure. The job moves to failed immediately."""


class TransientJobError(JobError):
    """Retryable failure. The worker schedules another attempt when attempts remain."""
