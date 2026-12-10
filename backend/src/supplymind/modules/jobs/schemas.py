"""Ops-facing job status schemas. Enqueue stays internal (code-only)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class JobStatusCounts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pending: int = 0
    running: int = 0
    succeeded: int = 0
    failed: int = 0
    cancelled: int = 0


class JobTypeCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_type: str
    count: int = Field(ge=0)


class NotificationStatusCounts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pending_delivery: int = 0
    sending: int = 0
    sent: int = 0
    deferred: int = 0
    failed: int = 0


class DeferredReasonCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str
    count: int = Field(ge=0)


class FailedJobTypeCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_type: str
    count: int = Field(ge=0)


class JobQueueSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    counts: JobStatusCounts
    generated_at: str
    registered_job_types: list[str] = Field(default_factory=list)
    by_job_type: list[JobTypeCount] = Field(default_factory=list)
    failed_by_job_type: list[FailedJobTypeCount] = Field(default_factory=list)
    retry_exhausted: int = Field(default=0, ge=0)
    abandoned_running: int = Field(default=0, ge=0)
    notifications: NotificationStatusCounts = Field(default_factory=NotificationStatusCounts)
    deferred_reasons: list[DeferredReasonCount] = Field(default_factory=list)
    smtp_related_failures: int = Field(default=0, ge=0)
