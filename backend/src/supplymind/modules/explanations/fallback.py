"""Deterministic non-AI fallback explanations. Not a local model."""

from __future__ import annotations

from supplymind.modules.explanations.schemas import (
    AllowedAction,
    ExplanationContent,
    ExplanationRequest,
    FactorExplanation,
    ProviderResult,
    RecommendedAction,
)
from supplymind.modules.explanations.validation import validate_explanation_content


def build_fallback_result(
    request: ExplanationRequest,
    *,
    reason: str,
) -> ProviderResult:
    content = _fallback_content(request)
    content = validate_explanation_content(content, request)
    return ProviderResult(
        content=content,
        source="fallback",
        provider="deterministic",
        model=None,
        prompt_tokens=None,
        completion_tokens=None,
        estimated_cost=None,
        fallback_reason=reason,
    )


def _fallback_content(request: ExplanationRequest) -> ExplanationContent:
    band = request.risk.band or "unknown"
    confidence = request.risk.confidence or "unknown"
    chance = request.risk.stockout_chance_pct
    cover = request.risk.days_of_cover
    stock = request.inventory.stock_on_hand
    reorder = request.inventory.reorder_threshold
    demand = request.inventory.daily_demand

    if chance is not None:
        summary = f"Stock-out chance is about {chance}% ({band} band)."
    elif request.risk.band is not None:
        summary = f"Risk band is {band}; probability withheld for evidence reasons."
    else:
        summary = "Risk numbers are limited by available evidence."

    body_parts = [
        f"{request.product_label.capitalize()} has {stock} units on hand",
        f"against a reorder threshold of {reorder}",
    ]
    if demand is not None:
        body_parts.append(f"with estimated daily demand near {demand}")
    if cover is not None:
        body_parts.append(f"and about {cover} days of cover")
    explanation = (
        ", ".join(body_parts) + ". Figures come from the SupplyMind risk snapshot; this text is a "
        "deterministic fallback, not an AI model."
    )
    if len(explanation) > 700:
        explanation = explanation[:697] + "..."

    factor_rows: list[FactorExplanation] = []
    for factor in request.factors:
        if factor.evidence_tier == "insufficient":
            text = f"{factor.id.replace('_', ' ')} lacks enough evidence to attribute a share."
        elif factor.share_pct is not None:
            text = (
                f"{factor.id.replace('_', ' ')} is associated with about "
                f"{factor.share_pct}% of the modelled risk under stated assumptions."
            )
        else:
            text = (
                f"{factor.id.replace('_', ' ')} is recorded as "
                f"{factor.evidence_tier.replace('_', ' ')} without a presented share."
            )
        factor_rows.append(FactorExplanation(id=factor.id, explanation=text[:240]))

    action = _choose_action(request)
    action_text = {
        "order_earlier": "Consider ordering earlier after confirming stock and lead times.",
        "check_backup_vendor": "Review the backup vendor option if primary lead times look weak.",
        "review_stock_count": "Verify the physical stock count before changing orders.",
        "monitor": "Monitor this product; evidence does not support a stronger action yet.",
    }[action]

    warnings = list(request.data_warnings[:5])
    if confidence == "low":
        warnings.append("Limited evidence: treat this explanation cautiously.")
    warnings.append("Deterministic fallback explanation; OpenAI was not used.")
    warnings = [item[:160] for item in warnings]

    return ExplanationContent(
        summary=summary[:200],
        factors=factor_rows,
        explanation=explanation[:700],
        recommended_action=RecommendedAction(action=action, text=action_text[:300]),
        warnings=warnings,
    )


def _choose_action(request: ExplanationRequest) -> AllowedAction:
    if request.risk.confidence == "low" or request.risk.band in {None, "low"}:
        return "monitor"
    if any(w.startswith("alert:reorder_point") for w in request.data_warnings):
        return "review_stock_count"
    if request.risk.band in {"high", "critical"}:
        if any(f.id == "vendor_reliability" for f in request.factors):
            return "order_earlier"
        return "check_backup_vendor"
    if request.inventory.stock_on_hand <= request.inventory.reorder_threshold:
        return "review_stock_count"
    return "monitor"
