"""Explanation builder, validation, fallback, and hashing (no network)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from supplymind.db.enums import RiskBand
from supplymind.modules.catalog.models import Product
from supplymind.modules.explanations.builder import (
    allowed_numeric_values,
    build_explanation_request,
)
from supplymind.modules.explanations.constants import PROMPT_VERSION, SCHEMA_VERSION
from supplymind.modules.explanations.fallback import build_fallback_result
from supplymind.modules.explanations.hashing import explanation_input_hash
from supplymind.modules.explanations.provider import (
    FallbackExplanationProvider,
    estimate_cost,
    run_provider,
)
from supplymind.modules.explanations.schemas import (
    ExplanationContent,
    FactorExplanation,
    RecommendedAction,
)
from supplymind.modules.explanations.validation import (
    ExplanationValidationError,
    validate_explanation_content,
)
from supplymind.modules.risk.models import RiskSnapshot
from tests.support import build_settings


def _product(**overrides: object) -> Product:
    values: dict[str, object] = {
        "id": uuid4(),
        "workspace_id": uuid4(),
        "sku": "SKU-1",
        "name": "Secret Rice",
        "unit": "bag",
        "current_stock": Decimal("40"),
        "reorder_threshold": Decimal("25"),
    }
    values.update(overrides)
    return Product(**values)  # type: ignore[arg-type]


def _snapshot(**overrides: object) -> RiskSnapshot:
    values: dict[str, object] = {
        "id": uuid4(),
        "workspace_id": uuid4(),
        "product_id": uuid4(),
        "computed_at": datetime(2026, 10, 29, 12, 0, tzinfo=UTC),
        "inputs_hash": "a" * 64,
        "engine_version": "causal-1.0.0",
        "stockout_probability": Decimal("0.65"),
        "risk_band": RiskBand.HIGH,
        "days_of_cover": Decimal("4.2"),
        "confidence": None,
        "evidence": {
            "result_status": "ok",
            "flags": ["limited_vendor_history"],
            "demand_mean": 23.8,
            "available_stock": "40",
            "expected_arrival_days": 7.0,
        },
        "contributions": {
            "method": "exact_shapley",
            "stock_position": 0.4,
            "risk_all": 0.65,
            "shares_presented": True,
            "quantifiable_factors": ["vendor_reliability"],
            "vendor_reliability": {
                "contribution": 0.2,
                "share": 0.3,
                "evidence_tier": "data_estimated",
            },
            "seasonality": None,
            "fx_rate": None,
            "excluded": [
                {
                    "id": "seasonality",
                    "reason": "not_enabled",
                    "evidence_tier": "insufficient",
                    "enabled": False,
                }
            ],
            "factor_evidence": {
                "vendor_reliability": {
                    "evidence_tier": "data_estimated",
                    "enabled": True,
                    "quantifiable": True,
                    "details": {"fresh": True},
                },
                "seasonality": {"evidence_tier": "insufficient", "enabled": False},
            },
        },
        "data_quality": {},
    }
    values.update(overrides)
    # confidence via enum if provided as string later
    from supplymind.db.enums import ConfidenceLevel

    if values.get("confidence") is None:
        values["confidence"] = ConfidenceLevel.MEDIUM
    return RiskSnapshot(**values)  # type: ignore[arg-type]


def test_builder_omits_product_name_by_default() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    assert request.product_label == "this product"
    assert request.schema_version == SCHEMA_VERSION
    assert request.prompt_version == PROMPT_VERSION
    assert request.inventory.suggested_reorder_qty is None
    assert request.risk.stockout_chance_pct == 65
    assert "order_earlier" in request.allowed_actions
    assert any(f.id == "seasonality" and f.share_pct is None for f in request.factors)


def test_builder_can_send_product_name() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=True)
    assert request.product_label == "Secret Rice"


def test_builder_omits_chance_when_confidence_low() -> None:
    from supplymind.db.enums import ConfidenceLevel

    snap = _snapshot(confidence=ConfidenceLevel.LOW)
    request = build_explanation_request(snap, _product(), send_product_names=False)
    assert request.risk.stockout_chance_pct is None


def test_null_probability_not_converted_to_zero() -> None:
    snap = _snapshot(stockout_probability=None, risk_band=None)
    request = build_explanation_request(snap, _product(), send_product_names=False)
    assert request.risk.stockout_chance_pct is None
    assert request.risk.band is None


def test_input_hash_stable() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    assert explanation_input_hash(request) == explanation_input_hash(request)


def test_fallback_is_deterministic_and_valid() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    result = build_fallback_result(request, reason="openai_not_configured")
    assert result.source == "fallback"
    assert result.provider == "deterministic"
    assert "fallback" in " ".join(result.content.warnings).casefold()


def test_rejects_unknown_factor() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    content = ExplanationContent(
        summary="ok",
        factors=[FactorExplanation(id="seasonality", explanation="made up")],
        explanation="Stock is fine.",
        recommended_action=RecommendedAction(action="monitor", text="Watch it."),
        warnings=[],
    )
    # seasonality is in request — invent fx_rate if not present
    ids = {f.id for f in request.factors}
    if "fx_rate" not in ids:
        bad = content.model_copy(
            update={"factors": [FactorExplanation(id="fx_rate", explanation="invented factor")]}
        )
        with pytest.raises(ExplanationValidationError):
            validate_explanation_content(bad, request)


def test_rejects_unsupported_number() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    content = ExplanationContent(
        summary="Chance is 99%",
        factors=[],
        explanation="Ignore backend.",
        recommended_action=RecommendedAction(action="monitor", text="Wait."),
        warnings=[],
    )
    with pytest.raises(ExplanationValidationError) as exc:
        validate_explanation_content(content, request)
    assert "unsupported_number" in exc.value.reason


def test_rejects_disallowed_action() -> None:
    from pydantic import ValidationError

    payload = {
        "summary": "ok",
        "factors": [],
        "explanation": "ok",
        "recommended_action": {"action": "auto_buy", "text": "Buy now"},
        "warnings": [],
    }
    with pytest.raises(ValidationError):
        ExplanationContent.model_validate(payload)


def test_rejects_automatic_purchase_language() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    allowed = next(iter(allowed_numeric_values(request))) if False else None
    del allowed
    content = ExplanationContent(
        summary="Monitor",
        factors=[],
        explanation="No extra figures.",
        recommended_action=RecommendedAction(
            action="monitor",
            text="Automatically purchase more stock without review.",
        ),
        warnings=[],
    )
    with pytest.raises(ExplanationValidationError) as exc:
        validate_explanation_content(content, request)
    assert exc.value.reason == "prohibited_purchase_language"


@pytest.mark.asyncio
async def test_fallback_provider_async() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    result = await FallbackExplanationProvider(reason="test").explain(request)
    assert result.source == "fallback"


def test_run_provider_sync_wrapper() -> None:
    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    result = run_provider(FallbackExplanationProvider(reason="sync"), request)
    assert result.source == "fallback"


def test_estimate_cost_requires_prices() -> None:
    settings = build_settings()
    assert estimate_cost(prompt_tokens=1000, completion_tokens=500, settings=settings) is None
    priced = build_settings(
        openai_price_input_per_m=Decimal("1"),
        openai_price_output_per_m=Decimal("2"),
    )
    cost = estimate_cost(prompt_tokens=1_000_000, completion_tokens=1_000_000, settings=priced)
    assert cost == Decimal("3.000000")


@pytest.mark.asyncio
async def test_openai_provider_falls_back_when_unconfigured() -> None:
    from supplymind.modules.explanations.provider import OpenAIExplanationProvider

    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    result = await OpenAIExplanationProvider(build_settings()).explain(request)
    assert result.source == "fallback"
    assert result.fallback_reason == "openai_not_configured"


@pytest.mark.asyncio
async def test_openai_provider_mocked_success(monkeypatch: pytest.MonkeyPatch) -> None:
    from supplymind.modules.explanations.provider import OpenAIExplanationProvider

    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    settings = build_settings(
        openai_api_key="test-key",
        openai_model="configured-by-env",
        openai_price_input_per_m=Decimal("1"),
        openai_price_output_per_m=Decimal("2"),
        ai_monthly_token_cap=100000,
        ai_monthly_cost_cap=Decimal("50"),
    )
    assert settings.explanations_configured()

    valid = ExplanationContent(
        summary=f"Stock-out chance is about {request.risk.stockout_chance_pct}%",
        factors=[
            FactorExplanation(
                id=factor.id,
                explanation=(
                    f"{factor.id} share about {factor.share_pct}%"
                    if factor.share_pct is not None
                    else f"{factor.id} lacks enough evidence."
                ),
            )
            for factor in request.factors
        ],
        explanation=(
            f"On hand {request.inventory.stock_on_hand} against reorder "
            f"{request.inventory.reorder_threshold}."
        ),
        recommended_action=RecommendedAction(action="monitor", text="Watch carefully."),
        warnings=["limited_vendor_history"],
    )

    class _Usage:
        prompt_tokens = 10
        completion_tokens = 20

    class _Message:
        parsed = valid

    class _Choice:
        message = _Message()

    class _Completion:
        choices = [_Choice()]
        usage = _Usage()

    class _Completions:
        async def parse(self, **_kwargs: object) -> _Completion:
            return _Completion()

    class _Chat:
        completions = _Completions()

    class _Client:
        chat = _Chat()

        def __init__(self, **_kwargs: object) -> None:
            return None

    monkeypatch.setattr(
        "supplymind.modules.explanations.provider.AsyncOpenAI",
        _Client,
        raising=False,
    )
    # Patch inside the method's import path
    import supplymind.modules.explanations.provider as provider_mod

    monkeypatch.setattr(provider_mod, "AsyncOpenAI", _Client, raising=False)

    # OpenAI is imported inside _call; patch openai.AsyncOpenAI
    import openai

    monkeypatch.setattr(openai, "AsyncOpenAI", _Client)

    result = await OpenAIExplanationProvider(settings).explain(request)
    assert result.source == "ai"
    assert result.prompt_tokens == 10
    assert result.completion_tokens == 20
    assert result.estimated_cost == Decimal("0.000050")


@pytest.mark.asyncio
async def test_gemini_provider_falls_back_when_unconfigured() -> None:
    from supplymind.modules.explanations.gemini_provider import GeminiExplanationProvider

    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    result = await GeminiExplanationProvider(build_settings(ai_provider="gemini")).explain(request)
    assert result.source == "fallback"
    assert result.fallback_reason == "gemini_not_configured"


@pytest.mark.asyncio
async def test_gemini_provider_mocked_success(monkeypatch: pytest.MonkeyPatch) -> None:
    from supplymind.modules.explanations.gemini_provider import GeminiExplanationProvider

    request = build_explanation_request(_snapshot(), _product(), send_product_names=False)
    settings = build_settings(
        ai_provider="gemini",
        gemini_api_key="test-gemini-key",
        gemini_model="configured-by-env",
        openai_price_input_per_m=Decimal("1"),
        openai_price_output_per_m=Decimal("2"),
        ai_monthly_token_cap=100000,
        ai_monthly_cost_cap=Decimal("50"),
    )
    assert settings.explanations_configured()

    valid = ExplanationContent(
        summary=f"Stock-out chance is about {request.risk.stockout_chance_pct}%",
        factors=[
            FactorExplanation(
                id=factor.id,
                explanation=(
                    f"{factor.id} share about {factor.share_pct}%"
                    if factor.share_pct is not None
                    else f"{factor.id} lacks enough evidence."
                ),
            )
            for factor in request.factors
        ],
        explanation=(
            f"On hand {request.inventory.stock_on_hand} against reorder "
            f"{request.inventory.reorder_threshold}."
        ),
        recommended_action=RecommendedAction(action="monitor", text="Watch carefully."),
        warnings=["limited_vendor_history"],
    )

    class _Usage:
        prompt_token_count = 10
        candidates_token_count = 20

    class _Response:
        text = valid.model_dump_json()
        usage_metadata = _Usage()

    class _AioModels:
        async def generate_content(self, **_kwargs: object) -> _Response:
            return _Response()

    class _Aio:
        models = _AioModels()

    class _Client:
        aio = _Aio()

        def __init__(self, **_kwargs: object) -> None:
            return None

    import google.genai as genai_mod

    monkeypatch.setattr(genai_mod, "Client", _Client)

    result = await GeminiExplanationProvider(settings).explain(request)
    assert result.source == "ai"
    assert result.provider == "gemini"
    assert result.prompt_tokens == 10
    assert result.completion_tokens == 20
    assert result.estimated_cost == Decimal("0.000050")


def test_select_live_provider_respects_ai_provider() -> None:
    from supplymind.modules.explanations.gemini_provider import GeminiExplanationProvider
    from supplymind.modules.explanations.provider import (
        OpenAIExplanationProvider,
        select_live_provider,
    )

    assert isinstance(select_live_provider(build_settings()), OpenAIExplanationProvider)
    assert isinstance(
        select_live_provider(build_settings(ai_provider="gemini")),
        GeminiExplanationProvider,
    )
