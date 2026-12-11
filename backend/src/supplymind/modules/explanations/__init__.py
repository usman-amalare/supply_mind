"""External AI explanations over verified risk snapshots (Stage 12).

Deterministic fallback is ordinary application logic, not a local AI model.
Live calls require explanations_configured() for the selected AI_PROVIDER
(openai or gemini): API key, model, token prices, and monthly caps.
"""

from supplymind.modules.explanations.service import ExplanationService

__all__ = ["ExplanationService"]
