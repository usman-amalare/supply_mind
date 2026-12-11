"""Typed settings. Secrets have no code defaults. See docs/DECISIONS.md D-009 and D-010."""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_FORBIDDEN_SECRETS = frozenset(
    {
        "change-me",
        "changeme",
        "secret",
        "password",
        "supplymind",
        "placeholder",
        "dev-secret",
        "test-secret",
    }
)
_EXAMPLE_DATABASE_CREDENTIALS = "supplymind:supplymind@"


def _env_file() -> str:
    return str(Path(__file__).resolve().parents[3] / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"]
    app_secret: SecretStr
    database_url: str
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    frontend_origins: str = ""
    session_cookie_name: str = "supplymind_session"
    session_cookie_secure: bool = False
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    session_absolute_timeout_hours: int = Field(default=12, gt=0)
    session_idle_timeout_hours: int = Field(default=1, gt=0)
    csrf_header_name: str = "X-CSRF-Token"
    # RFC 9106 low-memory Argon2id profile (argon2-cffi PasswordHasher default).
    argon2_time_cost: int = Field(default=3, ge=1, le=10)
    argon2_memory_cost: int = Field(default=65536, ge=8192, le=1_048_576)
    argon2_parallelism: int = Field(default=4, ge=1, le=16)
    password_reset_ttl_minutes: int = Field(default=30, ge=5, le=120)
    auth_rate_limit_attempts: int = Field(default=20, ge=1, le=1000)
    auth_rate_limit_window_seconds: int = Field(default=600, ge=1, le=86_400)
    # Expensive OpenAI explanation-generation routes (assumed names; D-030).
    explanation_rate_limit_attempts: int = Field(default=30, ge=1, le=1000)
    explanation_rate_limit_window_seconds: int = Field(default=600, ge=1, le=86_400)
    # openai | gemini — selects the live explanation adapter when fully configured.
    ai_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    openai_timeout_s: float = Field(default=30, gt=0)
    openai_price_input_per_m: Decimal | None = None
    openai_price_output_per_m: Decimal | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None
    # Token prices used for metering (shared across providers until separate Gemini prices exist).
    ai_send_product_names: bool = False
    ai_monthly_token_cap: int | None = None
    ai_monthly_cost_cap: Decimal | None = None
    csv_max_bytes: int = Field(default=5_000_000, gt=0)
    csv_max_rows: int = Field(default=50_000, gt=0)
    # manual = owner-entered rates only. cbn_nfem = live CBN NFEM official rate (verified).
    fx_provider: Literal["manual", "cbn_nfem"] = "manual"
    fx_staleness_hours: int = Field(default=48, gt=0)
    fx_refresh_interval_hours: int = Field(default=6, gt=0)
    fx_http_timeout_s: float = Field(default=20.0, gt=0)
    smtp_host: str | None = None
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None
    smtp_from_name: str | None = Field(default="SupplyMind")
    # Legacy boolean; smtp_tls_mode takes precedence when set explicitly via env.
    smtp_use_tls: bool = False
    # none = plain (Mailpit); starttls = upgrade; implicit = TLS from connect (465).
    smtp_tls_mode: Literal["none", "starttls", "implicit"] | None = None
    smtp_timeout_s: float = Field(default=20.0, gt=0)
    smtp_enabled: bool = False
    email_verification_ttl_minutes: int = Field(default=60, ge=5, le=10080)
    # Stage 7 worker (ASSUMED names; PostgreSQL remains the queue).
    job_max_attempts: int = Field(default=5, ge=1, le=100)
    job_default_priority: int = Field(default=100)
    job_retry_base_seconds: float = Field(default=5.0, gt=0)
    job_retry_max_seconds: float = Field(default=3600.0, gt=0)
    job_poll_interval_seconds: float = Field(default=1.0, gt=0)
    job_lock_timeout_seconds: float = Field(default=300.0, gt=0)
    job_batch_size: int = Field(default=5, ge=1, le=100)
    # Empty disables /ops/jobs. When set, require header X-Ops-Token.
    ops_token: SecretStr | None = None

    @field_validator(
        "openai_model",
        "gemini_model",
        "smtp_host",
        "smtp_username",
        "smtp_from",
        "smtp_from_name",
        mode="before",
    )
    @classmethod
    def blank_string_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator(
        "openai_api_key",
        "gemini_api_key",
        "smtp_password",
        "ops_token",
        "openai_price_input_per_m",
        "openai_price_output_per_m",
        "ai_monthly_token_cap",
        "ai_monthly_cost_cap",
        mode="before",
    )
    @classmethod
    def blank_optional_to_none(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("database_url")
    @classmethod
    def postgresql_url(cls, value: str) -> str:
        if value.startswith("postgresql+psycopg2://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgresql+psycopg2://")
        elif value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgresql://")
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must be a PostgreSQL connection URL")
        return value

    @field_validator("ai_monthly_token_cap")
    @classmethod
    def token_cap_non_negative(cls, value: int | None) -> int | None:
        if value is not None and value < 0:
            raise ValueError("AI monthly token cap cannot be negative")
        return value

    @field_validator("ai_monthly_cost_cap", "openai_price_input_per_m", "openai_price_output_per_m")
    @classmethod
    def money_non_negative(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value < 0:
            raise ValueError("amounts cannot be negative")
        return value

    @model_validator(mode="after")
    def check_secrets_and_origins(self) -> Self:
        secret = self.app_secret.get_secret_value()
        if len(secret) < 32 or secret != secret.strip() or secret.casefold() in _FORBIDDEN_SECRETS:
            raise ValueError(
                "APP_SECRET must be at least 32 characters and must not be a placeholder"
            )
        origins = self.frontend_origin_list()
        if any(origin == "*" for origin in origins):
            raise ValueError("FRONTEND_ORIGINS cannot contain a wildcard")
        if self.session_cookie_samesite == "none" and not self.session_cookie_secure:
            raise ValueError("SameSite=None requires SESSION_COOKIE_SECURE=true")
        prices = (self.openai_price_input_per_m, self.openai_price_output_per_m)
        if (prices[0] is None) != (prices[1] is None):
            raise ValueError("Set both OpenAI token prices, or leave both empty")
        if self.app_env == "production":
            if not self.session_cookie_secure:
                raise ValueError("SESSION_COOKIE_SECURE must be true in production")
            if not origins or any(not origin.startswith("https://") for origin in origins):
                raise ValueError("Production FRONTEND_ORIGINS must list https origins")
            if _EXAMPLE_DATABASE_CREDENTIALS in self.database_url:
                raise ValueError("DATABASE_URL still uses the local example credentials")
        return self

    def frontend_origin_list(self) -> list[str]:
        return [item.strip() for item in self.frontend_origins.split(",") if item.strip()]

    def _metering_configured(self) -> bool:
        return bool(
            self.openai_price_input_per_m is not None
            and self.openai_price_output_per_m is not None
            and self.ai_monthly_token_cap is not None
            and self.ai_monthly_cost_cap is not None
        )

    def openai_explanations_configured(self) -> bool:
        key = self.openai_api_key.get_secret_value().strip() if self.openai_api_key else ""
        return bool(key and self.openai_model and self._metering_configured())

    def gemini_explanations_configured(self) -> bool:
        key = self.gemini_api_key.get_secret_value().strip() if self.gemini_api_key else ""
        return bool(key and self.gemini_model and self._metering_configured())

    def explanations_configured(self) -> bool:
        """True when the selected AI_PROVIDER is fully configured for live explanations.

        No model id, price, or cap is assumed. Live explanation calls stay off until then.
        """
        if self.ai_provider == "gemini":
            return self.gemini_explanations_configured()
        return self.openai_explanations_configured()

    def resolved_smtp_tls_mode(self) -> Literal["none", "starttls", "implicit"]:
        if self.smtp_tls_mode is not None:
            return self.smtp_tls_mode
        return "starttls" if self.smtp_use_tls else "none"

    def smtp_delivery_configured(self) -> bool:
        """True when delivery is explicitly enabled and host/from are set."""
        return bool(self.smtp_enabled and self.smtp_host and self.smtp_from)

    def public_app_base_url(self) -> str | None:
        origins = self.frontend_origin_list()
        return origins[0] if origins else None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    # Required values come from the environment. mypy cannot see that.
    return Settings()  # type: ignore[call-arg]
