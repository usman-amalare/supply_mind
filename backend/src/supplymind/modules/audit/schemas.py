"""Tenant-facing audit log read schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

JsonObject = dict[str, object]


class AuditLogView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    action: str
    entity_type: str
    entity_id: UUID | None = None
    actor: str | None = None
    before: JsonObject | None = None
    after: JsonObject | None = None
    request_id: str | None = None
    created_at: datetime


class AuditLogFilters(BaseModel):
    """Allowlisted query filters for GET /audit-logs."""

    model_config = ConfigDict(extra="forbid")

    action: str | None = Field(default=None, max_length=64)
    entity_type: str | None = Field(default=None, max_length=64)
