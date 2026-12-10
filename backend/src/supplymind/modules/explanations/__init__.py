"""External OpenAI explanations over verified risk snapshots (Stage 12).

Deterministic fallback is ordinary application logic, not a local AI model.
Live OpenAI calls require explanations_configured() (key, model, prices, caps).
"""

from supplymind.modules.explanations.service import ExplanationService

__all__ = ["ExplanationService"]
