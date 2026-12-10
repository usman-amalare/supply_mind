"""OpenAPI customization for the frozen contract (Stage 15).

Documents cookie sessions, CSRF, ops token, Retry-After, and Decimal-as-string
schemas without changing runtime authentication or JSON encoding behaviour.
"""

from __future__ import annotations

from typing import Any, cast

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute

from supplymind.api.csrf_policy import CSRF_EXEMPT_PATHS, UNSAFE_METHODS
from supplymind.config import Settings

SESSION_SCHEME = "SessionCookie"
CSRF_SCHEME = "CsrfHeader"
OPS_SCHEME = "OpsToken"

JsonObject = dict[str, Any]


def build_openapi_schema(app: FastAPI) -> JsonObject:
    """Build the OpenAPI document with SupplyMind contract metadata applied."""
    settings: Settings = app.state.settings
    schema = get_openapi(
        title=app.title,
        version=app.version,
        routes=app.routes,
        description=(
            "SupplyMind v1 API. Tenant workspace access comes from the authenticated "
            "session cookie, never from a client-supplied workspace id. Numerical risk "
            "and inventory values are produced by the backend risk engine; the external "
            "OpenAI model only explains verified facts."
        ),
    )
    components = schema.setdefault("components", {})
    components["securitySchemes"] = {
        SESSION_SCHEME: {
            "type": "apiKey",
            "in": "cookie",
            "name": settings.session_cookie_name,
            "description": (
                "HttpOnly server-side session cookie. Raw token values must never appear "
                "in request bodies, query strings, or examples."
            ),
        },
        CSRF_SCHEME: {
            "type": "apiKey",
            "in": "header",
            "name": settings.csrf_header_name,
            "description": (
                "CSRF token for cookie-authenticated unsafe methods (POST/PUT/PATCH/DELETE). "
                "Obtained from register/login responses or GET /api/v1/auth/csrf."
            ),
        },
        OPS_SCHEME: {
            "type": "apiKey",
            "in": "header",
            "name": "X-Ops-Token",
            "description": (
                "Operations token for /ops/* endpoints. Compared with configured OPS_TOKEN. "
                "When OPS_TOKEN is unset the endpoint returns 404. Never embed the token value "
                "in this document."
            ),
        },
    }
    _annotate_routes(app, schema, settings)
    _normalize_decimal_schemas(schema)
    return schema


def install_custom_openapi(app: FastAPI) -> None:
    def custom_openapi() -> JsonObject:
        cached = getattr(app, "openapi_schema", None)
        if isinstance(cached, dict) and cached:
            return cached
        schema = build_openapi_schema(app)
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]


def _annotate_routes(app: FastAPI, schema: JsonObject, settings: Settings) -> None:
    paths = cast(JsonObject, schema.get("paths") or {})
    # Probes and ops routes are registered on the app factory; annotate by path.
    for probe in ("/health", "/ready"):
        item = paths.get(probe)
        if isinstance(item, dict) and isinstance(item.get("get"), dict):
            item["get"].pop("security", None)
    ops_item = paths.get("/ops/jobs")
    if isinstance(ops_item, dict) and isinstance(ops_item.get("get"), dict):
        ops_item["get"]["security"] = [{OPS_SCHEME: []}]
        _ensure_ops_responses(ops_item["get"])

    for path, route in _iter_routes(app):
        path_item = paths.get(path)
        if not isinstance(path_item, dict):
            continue
        dep_names = _dependency_names(route)
        requires_auth = "get_auth_context" in dep_names
        requires_csrf = "require_csrf" in dep_names and path not in CSRF_EXEMPT_PATHS
        for method in route.methods or set():
            lower = method.lower()
            if lower not in {"get", "post", "put", "patch", "delete"}:
                continue
            operation = path_item.get(lower)
            if not isinstance(operation, dict):
                continue
            if path in {"/health", "/ready", "/ops/jobs"}:
                continue
            security: list[dict[str, list[str]]] = []
            if requires_auth:
                security.append({SESSION_SCHEME: []})
            if requires_csrf and method in UNSAFE_METHODS:
                security.append({CSRF_SCHEME: []})
            if security:
                operation["security"] = security
            elif not requires_auth and path.startswith("/api/v1/auth/"):
                # Public credential/recovery endpoints have no session yet.
                operation["security"] = []
            _ensure_retry_after(operation)
            if path in {"/api/v1/auth/register", "/api/v1/auth/login"} and lower == "post":
                _ensure_set_cookie_header(operation, settings)


def _iter_routes(app: FastAPI) -> list[tuple[str, APIRoute]]:
    found: list[tuple[str, APIRoute]] = []

    def walk(routes: list[object], prefix: str) -> None:
        for route in routes:
            if isinstance(route, APIRoute):
                path = route.path if route.path.startswith("/") else f"/{route.path}"
                found.append((prefix + path, route))
                continue
            original = getattr(route, "original_router", None)
            context = getattr(route, "include_context", None)
            if original is None or context is None:
                # Starlette plain routes (health/ready/docs) are annotated by path only.
                continue
            child_prefix = prefix + str(getattr(context, "prefix", "") or "")
            walk(list(original.routes), child_prefix)

    walk(list(app.routes), "")
    return found


def _dependency_names(route: APIRoute) -> set[str]:
    names: set[str] = set()
    stack = list(route.dependant.dependencies)
    while stack:
        item = stack.pop()
        call = item.call
        name = getattr(call, "__name__", "")
        if isinstance(name, str) and name:
            names.add(name)
        stack.extend(item.dependencies)
    for depends in route.dependencies:
        call = depends.dependency
        name = getattr(call, "__name__", "")
        if isinstance(name, str) and name:
            names.add(name)
    return names


def _ensure_retry_after(operation: JsonObject) -> None:
    responses = operation.get("responses")
    if not isinstance(responses, dict):
        return
    response_429 = responses.get("429")
    if not isinstance(response_429, dict):
        return
    headers = response_429.setdefault("headers", {})
    if not isinstance(headers, dict):
        return
    headers["Retry-After"] = {
        "description": (
            "Non-negative whole seconds until the rate-limit window may admit another "
            "request for this limiter bucket. Derived from the oldest counted attempt "
            "in the in-process window."
        ),
        "schema": {"type": "integer", "minimum": 1},
    }


def _ensure_set_cookie_header(operation: JsonObject, settings: Settings) -> None:
    responses = operation.setdefault("responses", {})
    if not isinstance(responses, dict):
        return
    for code in ("200", "201"):
        response = responses.get(code)
        if not isinstance(response, dict):
            continue
        headers = response.setdefault("headers", {})
        if not isinstance(headers, dict):
            continue
        headers["Set-Cookie"] = {
            "description": (
                f"Sets the HttpOnly `{settings.session_cookie_name}` session cookie. "
                "The cookie value is a secret and must not appear in examples."
            ),
            "schema": {"type": "string"},
        }


def _ensure_ops_responses(operation: JsonObject) -> None:
    responses = operation.setdefault("responses", {})
    if not isinstance(responses, dict):
        return
    if "401" not in responses:
        responses["401"] = {
            "description": "Missing or incorrect X-Ops-Token when OPS_TOKEN is configured.",
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelopeModel"}}
            },
        }
    if "404" not in responses:
        responses["404"] = {
            "description": "OPS_TOKEN is not configured; the endpoint is disabled.",
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelopeModel"}}
            },
        }


def _normalize_decimal_schemas(node: object) -> None:
    """Document Decimals as JSON strings (matching runtime response_model encoding)."""
    if isinstance(node, list):
        for item in node:
            _normalize_decimal_schemas(item)
        return
    if not isinstance(node, dict):
        return
    any_of = node.get("anyOf")
    if isinstance(any_of, list) and _looks_like_decimal_anyof(any_of):
        nullable = any(isinstance(part, dict) and part.get("type") == "null" for part in any_of)
        title = node.get("title")
        description = node.get("description")
        examples = node.get("examples")
        default = node.get("default")
        node.clear()
        if nullable:
            node["anyOf"] = [{"type": "string"}, {"type": "null"}]
        else:
            node["type"] = "string"
        if title is not None:
            node["title"] = title
        if description is not None:
            node["description"] = description
        else:
            node["description"] = (
                "Decimal encoded as a JSON string for exact fixed-point values "
                "(quantities and money). Prefer strings in requests as well."
            )
        if examples is not None:
            node["examples"] = examples
        if default is not None:
            node["default"] = default if not isinstance(default, (int, float)) else str(default)
        return
    for value in node.values():
        _normalize_decimal_schemas(value)


def _looks_like_decimal_anyof(parts: list[object]) -> bool:
    types: set[str] = set()
    for part in parts:
        if not isinstance(part, dict):
            return False
        # Reject object/array unions.
        if "properties" in part or "items" in part or "$ref" in part:
            return False
        type_name = part.get("type")
        if not isinstance(type_name, str):
            return False
        types.add(type_name)
    if "number" not in types or "string" not in types:
        return False
    allowed = {"number", "string", "null"}
    return types <= allowed


def deterministic_openapi_json(schema: JsonObject) -> str:
    """Stable JSON serialization for the committed artifact and drift checks."""
    import json

    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
