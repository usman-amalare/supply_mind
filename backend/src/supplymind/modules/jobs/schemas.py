"""Ops-facing job status schemas. Enqueue stays internal (code-only)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class JobStatusCounts(BaseModel):
    pending: int = 0
    running: int = 0
    succeeded: int = 0
    failed: int = 0
    cancelled: int = 0


class JobQueueSummary(BaseModel):
    counts: JobStatusCounts
    generated_at: str
    registered_job_types: list[str] = Field(default_factory=list)
