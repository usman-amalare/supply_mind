"""Deterministic input_hash for explanation cache keys."""

from __future__ import annotations

import hashlib
import json

from supplymind.modules.explanations.schemas import ExplanationRequest


def explanation_input_hash(request: ExplanationRequest) -> str:
    """Hash the canonical request JSON (sorted keys) for cache reuse."""
    payload = request.model_dump(mode="json", exclude_none=True)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
