"""Notification recipient verification request bodies."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class RecipientVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)


class RecipientVerificationConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    token: SecretStr = Field(min_length=16, max_length=256)
