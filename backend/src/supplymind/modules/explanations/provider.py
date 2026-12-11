"""ExplanationProvider protocol, OpenAI adapter, and deterministic fallback."""

from __future__ import annotations

import asyncio
import logging
import time
from decimal import Decimal
from typing import Protocol

from supplymind.config import Settings
from supplymind.modules.explanations.fallback import build_fallback_result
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

_logger = logging.getLogger("supplymind.explanations")

_SYSTEM_PROMPT = (
    "You explain SupplyMind inventory risk results for a Nigerian SME owner. "
    "Use ONLY the JSON facts provided. Do not recalculate risk, invent quantities, "
    "invent demand, invent supplier metrics, or claim proven causation. "
    "Recommendations must use an allowed_actions value and must not instruct "
    "automatic purchasing. Keep every number identical to a provided fact "
    "(rounding allowed). Respond with the required structured object only."
)


class ExplanationProvider(Protocol):
    async def explain(self, request: ExplanationRequest) -> ProviderResult: ...


class FallbackExplanationProvider:
    """Ordinary template logic — not a local AI model."""

    def __init__(self, *, reason: str = "fallback") -> None:
        self._reason = reason

    async def explain(self, request: ExplanationRequest) -> ProviderResult:
        return build_fallback_result(request, reason=self._reason)


class OpenAIExplanationProvider:
    """Official OpenAI SDK adapter. Live verification of model id is pending (D-028)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._failures = 0
        self._open_until = 0.0

    async def explain(self, request: ExplanationRequest) -> ProviderResult:
        if not self._settings.openai_explanations_configured():
            return build_fallback_result(request, reason="openai_not_configured")
        if time.monotonic() < self._open_until:
            return build_fallback_result(request, reason="circuit_open")

        try:
            first = await self._call(request, corrective=None)
            try:
                content = validate_explanation_content(first.content, request)
            except ExplanationValidationError as exc:
                _logger.warning("explanation validation failed reason=%s", exc.reason)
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
                provider="openai",
                model=self._settings.openai_model,
                prompt_tokens=first.prompt_tokens,
                completion_tokens=first.completion_tokens,
                estimated_cost=first.estimated_cost,
                fallback_reason=None,
            )
        except ExplanationValidationError as exc:
            _logger.warning("explanation rejected after retry reason=%s", exc.reason)
            self._note_failure()
            return build_fallback_result(request, reason=f"validation_failed:{exc.reason}")
        except Exception as exc:
            _logger.warning("openai explanation failed type=%s", type(exc).__name__)
            self._note_failure()
            return build_fallback_result(request, reason=f"provider_error:{type(exc).__name__}")

    async def _call(
        self,
        request: ExplanationRequest,
        *,
        corrective: str | None,
    ) -> ProviderResult:
        import openai

        key = self._settings.openai_api_key
        assert key is not None
        assert self._settings.openai_model is not None
        client = openai.AsyncOpenAI(
            api_key=key.get_secret_value(),
            timeout=self._settings.openai_timeout_s,
            max_retries=1,
        )
        user_payload = request.model_dump(mode="json", exclude_none=True)
        messages: list[dict[str, str]] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Explain these verified SupplyMind facts as structured output:\n{user_payload}"
                ),
            },
        ]
        if corrective:
            messages.append({"role": "user", "content": corrective})

        completion = await client.chat.completions.parse(
            model=self._settings.openai_model,
            messages=messages,  # type: ignore[arg-type]
            response_format=ExplanationContent,
        )
        parsed = completion.choices[0].message.parsed
        if parsed is None:
            raise ExplanationValidationError("empty_parsed_content")
        content = parse_explanation_content(parsed)
        usage = completion.usage

        prompt_tokens = None if usage is None else usage.prompt_tokens
        completion_tokens = None if usage is None else usage.completion_tokens
        cost = estimate_cost(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            settings=self._settings,
        )
        return ProviderResult(
            content=content,
            source="ai",
            provider="openai",
            model=self._settings.openai_model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost=cost,
        )

    def _note_failure(self) -> None:
        self._failures += 1
        if self._failures >= 3:
            self._open_until = time.monotonic() + 60.0
            self._failures = 0


def estimate_cost(
    *,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    settings: Settings,
) -> Decimal | None:
    if (
        prompt_tokens is None
        or completion_tokens is None
        or settings.openai_price_input_per_m is None
        or settings.openai_price_output_per_m is None
    ):
        return None
    inp = (Decimal(prompt_tokens) / Decimal(1_000_000)) * settings.openai_price_input_per_m
    out = (Decimal(completion_tokens) / Decimal(1_000_000)) * settings.openai_price_output_per_m
    return (inp + out).quantize(Decimal("0.000001"))


def select_live_provider(settings: Settings) -> ExplanationProvider:
    """Configuration-driven live adapter. Caps and fallback remain outside this helper."""
    if settings.ai_provider == "gemini":
        from supplymind.modules.explanations.gemini_provider import GeminiExplanationProvider

        return GeminiExplanationProvider(settings)
    return OpenAIExplanationProvider(settings)


def run_provider(provider: ExplanationProvider, request: ExplanationRequest) -> ProviderResult:
    """Sync entry for the Postgres worker."""
    return asyncio.run(provider.explain(request))
