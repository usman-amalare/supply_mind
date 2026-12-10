"""OpenAPI contract metadata, Decimal policy, and frozen-artifact drift checks."""

from __future__ import annotations

import json
from pathlib import Path

from supplymind.api.openapi import (
    CSRF_SCHEME,
    OPS_SCHEME,
    SESSION_SCHEME,
    build_openapi_schema,
    deterministic_openapi_json,
)
from supplymind.main import create_app
from tests.support import build_settings

REPO_ROOT = Path(__file__).resolve().parents[3]
FROZEN_OPENAPI = REPO_ROOT / "docs" / "openapi.json"

REQUIRED_API_PATHS = {
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/auth/logout",
    "/api/v1/auth/csrf",
    "/api/v1/auth/me",
    "/api/v1/workspace",
    "/api/v1/products",
    "/api/v1/vendors",
    "/api/v1/alerts",
    "/api/v1/audit-logs",
    "/api/v1/ai-usage",
    "/api/v1/products/{product_id}/explanation/generate",
    "/api/v1/risk-snapshots/{snapshot_id}/explanation/generate",
    "/ops/jobs",
    "/health",
    "/ready",
}


def _schema():
    return build_openapi_schema(create_app(build_settings()))


def test_openapi_declares_security_schemes() -> None:
    schema = _schema()
    schemes = schema["components"]["securitySchemes"]
    assert schemes[SESSION_SCHEME]["in"] == "cookie"
    assert schemes[SESSION_SCHEME]["name"] == "supplymind_session"
    assert schemes[CSRF_SCHEME]["in"] == "header"
    assert schemes[CSRF_SCHEME]["name"] == "X-CSRF-Token"
    assert schemes[OPS_SCHEME]["in"] == "header"
    assert schemes[OPS_SCHEME]["name"] == "X-Ops-Token"
    assert "sk-" not in json.dumps(schemes).lower()


def test_openapi_marks_authenticated_and_public_routes() -> None:
    schema = _schema()
    paths = schema["paths"]
    me = paths["/api/v1/auth/me"]["get"]
    assert {SESSION_SCHEME} == {next(iter(item)) for item in me["security"]}

    register = paths["/api/v1/auth/register"]["post"]
    assert register.get("security") == []

    login = paths["/api/v1/auth/login"]["post"]
    assert login.get("security") == []
    assert "Set-Cookie" in login["responses"]["200"]["headers"]

    generate = paths["/api/v1/products/{product_id}/explanation/generate"]["post"]
    security_keys = {next(iter(item)) for item in generate["security"]}
    assert security_keys == {SESSION_SCHEME, CSRF_SCHEME}
    assert "Retry-After" in generate["responses"]["429"]["headers"]

    snapshot_generate = paths["/api/v1/risk-snapshots/{snapshot_id}/explanation/generate"]["post"]
    assert "Retry-After" in snapshot_generate["responses"]["429"]["headers"]

    audit = paths["/api/v1/audit-logs"]["get"]
    assert {SESSION_SCHEME} == {next(iter(item)) for item in audit["security"]}
    assert CSRF_SCHEME not in {next(iter(item)) for item in audit["security"]}

    ops = paths["/ops/jobs"]["get"]
    assert ops["security"] == [{OPS_SCHEME: []}]
    assert "401" in ops["responses"]
    assert "404" in ops["responses"]


def test_openapi_includes_required_paths() -> None:
    paths = set(_schema()["paths"])
    missing = REQUIRED_API_PATHS - paths
    assert not missing, sorted(missing)


def test_decimal_fields_are_documented_as_strings() -> None:
    schema = _schema()
    schemas = schema["components"]["schemas"]
    product = schemas["ProductView"]["properties"]
    assert product["current_stock"]["type"] == "string"
    assert product["reorder_threshold"]["type"] == "string"
    unit_cost = product["unit_cost"]
    assert unit_cost["anyOf"][0]["type"] == "string"
    assert unit_cost["anyOf"][1]["type"] == "null"

    fx = schemas["FxManualCreate"]["properties"]["rate"]
    assert fx["type"] == "string"

    usage = schemas["AiUsageView"]["properties"]["estimated_cost"]
    assert usage["type"] == "string"


def test_openapi_export_is_deterministic() -> None:
    first = deterministic_openapi_json(_schema())
    second = deterministic_openapi_json(_schema())
    assert first == second
    parsed = json.loads(first)
    assert parsed["openapi"].startswith("3.1")


def test_committed_openapi_matches_application() -> None:
    assert FROZEN_OPENAPI.is_file(), "docs/openapi.json missing; run scripts/export_openapi.py"
    generated = deterministic_openapi_json(_schema())
    committed = FROZEN_OPENAPI.read_text(encoding="utf-8")
    assert committed == generated
