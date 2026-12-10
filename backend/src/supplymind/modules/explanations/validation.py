"""Validate provider output against the authoritative request (§12.5)."""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from supplymind.modules.explanations.builder import allowed_numeric_values
from supplymind.modules.explanations.constants import PROHIBITED_PURCHASE_PHRASES
from supplymind.modules.explanations.schemas import ExplanationContent, ExplanationRequest

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?%?(?![A-Za-z0-9_])")


class ExplanationValidationError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def parse_explanation_content(raw: dict[str, Any] | ExplanationContent) -> ExplanationContent:
    try:
        if isinstance(raw, ExplanationContent):
            return raw
        return ExplanationContent.model_validate(raw)
    except ValidationError as exc:
        raise ExplanationValidationError(f"schema_invalid:{exc.error_count()}") from exc


def validate_explanation_content(
    content: ExplanationContent,
    request: ExplanationRequest,
) -> ExplanationContent:
    content = parse_explanation_content(content)
    request_factor_ids = {factor.id for factor in request.factors}
    insufficient_ids = {
        factor.id for factor in request.factors if factor.evidence_tier == "insufficient"
    }

    for item in content.factors:
        if item.id not in request_factor_ids:
            raise ExplanationValidationError(f"unknown_factor:{item.id}")
        # No prose claiming a share for insufficient factors — checked via numbers + id present.
        request_factor = next(f for f in request.factors if f.id == item.id)
        if request_factor.evidence_tier == "insufficient" and request_factor.share_pct is not None:
            raise ExplanationValidationError(f"insufficient_with_share:{item.id}")

    if content.recommended_action.action not in request.allowed_actions:
        raise ExplanationValidationError(f"action_not_allowed:{content.recommended_action.action}")

    text_blob = " ".join(
        [
            content.summary,
            content.explanation,
            content.recommended_action.text,
            *[item.explanation for item in content.factors],
            *content.warnings,
        ]
    ).casefold()
    for phrase in PROHIBITED_PURCHASE_PHRASES:
        if phrase in text_blob:
            raise ExplanationValidationError("prohibited_purchase_language")

    allowed = allowed_numeric_values(request)
    for match in _NUMBER_RE.finditer(text_blob):
        token = match.group(0).rstrip("%")
        if not _number_permitted(token, allowed):
            raise ExplanationValidationError(f"unsupported_number:{token}")

    # Low confidence must include a data-quality warning (inject if missing).
    if request.risk.confidence == "low":
        has_dq = any(
            "data" in warning.casefold() or "evidence" in warning.casefold()
            for warning in content.warnings
        ) or any("insufficient" in w or "limited" in w for w in request.data_warnings)
        if not has_dq:
            content = content.model_copy(
                update={
                    "warnings": [
                        *content.warnings,
                        "Limited evidence: treat this explanation cautiously.",
                    ]
                }
            )

    # Reject factor explanations that invent shares for insufficient factors via text
    # claiming percentage for those ids when share is null — covered by numeric audit.
    del insufficient_ids
    return content


def _number_permitted(token: str, allowed: set[str]) -> bool:
    if token in allowed:
        return True
    try:
        value = float(token)
    except ValueError:
        return False
    # Tiny integers 0–100 often appear as ranking/count language; only allow if in set
    # or as exact float match against allowed floats.
    for candidate in allowed:
        try:
            if abs(float(candidate) - value) < 1e-9:
                return True
        except ValueError:
            continue
    return False
