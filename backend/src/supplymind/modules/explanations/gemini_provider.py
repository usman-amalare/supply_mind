"""Google Gemini adapter for the existing ExplanationProvider contract.

API keys stay in backend settings only. Output is validated with the same
ExplanationContent schema as OpenAI. Live model availability must be verified
before production use.
"""

from __future__ import annotations

import json
import logging
import time

from supplymind.config import Settings
from supplymind.modules.explanations.fallback import build_fallback_result
from supplymind.modules.explanations.provider import _SYSTEM_PROMPT, estimate_cost
from supplymind.modules.explanations.schemas import (
    ExplanationContent,
    ExplanationRequest,
    ProviderResult,
)
from supplymind.modules.explanations.validation import (
    ExplanationValidationError,
    parse_explanation_content,
    validate_explanation_content,
)

_logger = logging.getLogger("supplymind.explanations.gemini")


class GeminiExplanationProvider:
    """Official Google GenAI SDK adapter. Does not recalculate risk numbers."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._failures = 0
        self._open_until = 0.0

    async def explain(self, request: ExplanationRequest) -> ProviderResult:
        if not self._settings.gemini_explanations_configured():
            return build_fallback_result(request, reason="gemini_not_configured")
        if time.monotonic() < self._open_until:
            return build_fallback_result(request, reason="circuit_open")

        try:
            first = await self._call(request, corrective=None)
            try:
                content = validate_explanation_content(first.content, request)
            except ExplanationValidationError as exc:
                _logger.warning("gemini explanation validation failed reason=%s", exc.reason)
                second = await self._call(
                    request,
                    corrective=(
                        f"Previous response was rejected ({exc.reason}). "
                        "Use only allowed factor ids and numbers from the request."
                    ),
                )
                content = validate_explanation_content(second.content, request)
                first = second
            self._failures = 0
            return ProviderResult(
                content=content,
                source="ai",
                provider="gemini",
                model=self._settings.gemini_model,
                prompt_tokens=first.prompt_tokens,
                completion_tokens=first.completion_tokens,
                estimated_cost=first.estimated_cost,
                fallback_reason=None,
            )
        except ExplanationValidationError as exc:
            _logger.warning("gemini explanation rejected after retry reason=%s", exc.reason)
            self._note_failure()
            return build_fallback_result(request, reason=f"validation_failed:{exc.reason}")
        except Exception as exc:
            _logger.warning("gemini explanation failed type=%s", type(exc).__name__)
            self._note_failure()
            return build_fallback_result(request, reason=f"provider_error:{type(exc).__name__}")

    async def _call(
        self,
        request: ExplanationRequest,
        *,
        corrective: str | None,
    ) -> ProviderResult:
        from google import genai
        from google.genai import types

        key = self._settings.gemini_api_key
        assert key is not None
        assert self._settings.gemini_model is not None
        timeout_ms = int(self._settings.openai_timeout_s * 1000)
        client = genai.Client(
            api_key=key.get_secret_value(),
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        user_payload = request.model_dump(mode="json", exclude_none=True)
        prompt = (
            f"{_SYSTEM_PROMPT}\n\n"
            f"Explain these verified SupplyMind facts as JSON matching the schema:\n"
            f"{json.dumps(user_payload, default=str)}"
        )
        if corrective:
            prompt = f"{prompt}\n\nCorrection: {corrective}"

        # Prefer native structured output when the SDK accepts the Pydantic model;
        # still validate with SupplyMind's contract afterward.
        response = await client.aio.models.generate_content(
            model=self._settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ExplanationContent,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise ExplanationValidationError("empty_parsed_content")
        parsed = ExplanationContent.model_validate_json(text)
        content = parse_explanation_content(parsed)

        prompt_tokens = None
        completion_tokens = None
        usage = getattr(response, "usage_metadata", None)
        if usage is not None:
            prompt_tokens = getattr(usage, "prompt_token_count", None)
            completion_tokens = getattr(usage, "candidates_token_count", None)

        cost = estimate_cost(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            settings=self._settings,
        )
        return ProviderResult(
            content=content,
            source="ai",
            provider="gemini",
            model=self._settings.gemini_model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost=cost,
        )

    def _note_failure(self) -> None:
        self._failures += 1
        if self._failures >= 3:
            self._open_until = time.monotonic() + 60.0
            self._failures = 0
