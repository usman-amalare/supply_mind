from __future__ import annotations

from fastapi import FastAPI
from fastapi.routing import APIRoute

from supplymind.api.csrf_policy import CSRF_EXEMPT_PATHS, UNSAFE_METHODS
from supplymind.main import create_app
from tests.support import build_settings

# Tenant-data routes that exist in this stage, and the tests that isolate them.
# Adding a product, vendor, or other tenant route without an entry fails this test.
ISOLATION_TESTS = {
    ("GET", "/api/v1/workspace"): "test_workspace_query_cannot_switch_tenant",
    ("PATCH", "/api/v1/workspace"): "test_workspace_body_cannot_switch_tenant",
    ("GET", "/api/v1/workspace/settings"): "test_settings_are_isolated_between_workspaces",
    ("PATCH", "/api/v1/workspace/settings"): "test_settings_patch_cannot_change_another_workspace",
    (
        "POST",
        "/api/v1/workspace/notification-recipients/verification-requests",
    ): "test_notification_recipient_verification_is_isolated",
    (
        "POST",
        "/api/v1/workspace/notification-recipients/verifications",
    ): "test_notification_recipient_verification_is_isolated",
    ("GET", "/api/v1/onboarding"): "test_onboarding_isolation_and_csrf",
    ("POST", "/api/v1/onboarding/advance"): "test_onboarding_isolation_and_csrf",
    ("POST", "/api/v1/sales-imports"): "test_sales_routes_are_isolated",
    ("GET", "/api/v1/sales-imports"): "test_sales_list_query_cannot_switch_tenant",
    ("GET", "/api/v1/sales-imports/{import_id}"): "test_sales_routes_are_isolated",
    ("GET", "/api/v1/sales-imports/{import_id}/rows"): "test_sales_routes_are_isolated",
    ("POST", "/api/v1/sales-imports/{import_id}/commit"): "test_sales_routes_are_isolated",
    ("GET", "/api/v1/products/{product_id}/sales-daily"): "test_sales_routes_are_isolated",
    ("GET", "/api/v1/products/{product_id}/sales-coverage"): "test_sales_routes_are_isolated",
    ("POST", "/api/v1/orders"): "test_orders_are_isolated",
    ("GET", "/api/v1/orders"): "test_orders_are_isolated",
    ("GET", "/api/v1/orders/{order_id}"): "test_orders_are_isolated",
    ("POST", "/api/v1/orders/{order_id}/receipts"): "test_orders_are_isolated",
    ("POST", "/api/v1/orders/{order_id}/cancel"): "test_orders_are_isolated",
    (
        "GET",
        "/api/v1/vendors/{vendor_id}/delivery-performance",
    ): "test_orders_are_isolated",
    ("GET", "/api/v1/risk-snapshots"): "test_risk_routes_are_isolated",
    ("GET", "/api/v1/products/{product_id}/risk"): "test_risk_routes_are_isolated",
    (
        "GET",
        "/api/v1/products/{product_id}/risk/history",
    ): "test_risk_routes_are_isolated",
    (
        "POST",
        "/api/v1/products/{product_id}/risk/recalculate",
    ): "test_risk_routes_are_isolated",
    ("GET", "/api/v1/fx/status"): "test_fx_routes_require_auth",
    ("POST", "/api/v1/fx/manual"): "test_fx_routes_require_auth",
    ("POST", "/api/v1/fx/refresh"): "test_fx_routes_require_auth",
    ("GET", "/api/v1/alerts"): "test_alerts_are_isolated",
    ("GET", "/api/v1/alerts/{alert_id}"): "test_alerts_are_isolated",
    ("POST", "/api/v1/alerts/{alert_id}/acknowledge"): "test_alerts_are_isolated",
    ("POST", "/api/v1/alerts/{alert_id}/resolve"): "test_alerts_are_isolated",
    ("GET", "/api/v1/products/{product_id}/explanation"): "test_explanations_are_isolated",
    (
        "POST",
        "/api/v1/products/{product_id}/explanation/generate",
    ): "test_explanations_are_isolated",
    (
        "GET",
        "/api/v1/risk-snapshots/{snapshot_id}/explanation",
    ): "test_explanations_are_isolated",
    (
        "POST",
        "/api/v1/risk-snapshots/{snapshot_id}/explanation/generate",
    ): "test_explanations_are_isolated",
    ("GET", "/api/v1/audit-logs"): "test_audit_logs_and_ai_usage_are_isolated",
    ("GET", "/api/v1/ai-usage"): "test_audit_logs_and_ai_usage_are_isolated",
    ("GET", "/api/v1/vendors"): "test_vendors_list_cannot_see_other_workspace",
    ("POST", "/api/v1/vendors"): "test_catalog_create_rejects_foreign_workspace_id",
    ("GET", "/api/v1/vendors/{vendor_id}"): "test_vendors_list_cannot_see_other_workspace",
    ("PATCH", "/api/v1/vendors/{vendor_id}"): "test_vendors_list_cannot_see_other_workspace",
    ("POST", "/api/v1/vendors/{vendor_id}/archive"): "test_vendors_list_cannot_see_other_workspace",
    ("GET", "/api/v1/products"): "test_products_list_cannot_see_other_workspace",
    ("POST", "/api/v1/products"): "test_catalog_create_rejects_foreign_workspace_id",
    ("GET", "/api/v1/products/{product_id}"): "test_products_list_cannot_see_other_workspace",
    ("PATCH", "/api/v1/products/{product_id}"): "test_products_list_cannot_see_other_workspace",
    (
        "POST",
        "/api/v1/products/{product_id}/archive",
    ): "test_products_list_cannot_see_other_workspace",
    ("GET", "/api/v1/products/{product_id}/vendors"): "test_cannot_link_foreign_vendor_or_product",
    (
        "PUT",
        "/api/v1/products/{product_id}/vendors/{role}",
    ): "test_product_vendors_assign_isolation",
    (
        "DELETE",
        "/api/v1/products/{product_id}/vendors/{role}",
    ): "test_product_vendors_remove_isolation",
    (
        "POST",
        "/api/v1/products/{product_id}/stock-adjustments",
    ): "test_stock_routes_are_isolated",
    (
        "GET",
        "/api/v1/products/{product_id}/stock-adjustments",
    ): "test_stock_routes_are_isolated",
    ("GET", "/api/v1/products/{product_id}/stock"): "test_stock_summary_isolation",
    ("GET", "/api/v1/platform-admin/me"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/csrf"): "test_platform_admin_authorization",
    ("POST", "/api/v1/platform-admin/logout"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/overview"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/workspaces"): "test_platform_admin_authorization",
    (
        "GET",
        "/api/v1/platform-admin/workspaces/{workspace_id}",
    ): "test_platform_admin_authorization",
    (
        "POST",
        "/api/v1/platform-admin/workspaces/{workspace_id}/suspend",
    ): "test_platform_admin_authorization",
    (
        "POST",
        "/api/v1/platform-admin/workspaces/{workspace_id}/reactivate",
    ): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/users"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/users/{user_id}"): "test_platform_admin_authorization",
    (
        "POST",
        "/api/v1/platform-admin/users/{user_id}/suspend",
    ): "test_platform_admin_authorization",
    (
        "POST",
        "/api/v1/platform-admin/users/{user_id}/reactivate",
    ): "test_platform_admin_authorization",
    (
        "POST",
        "/api/v1/platform-admin/users/{user_id}/revoke-sessions",
    ): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/ai-usage"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/jobs/summary"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/health"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/audit-logs"): "test_platform_admin_authorization",
    ("GET", "/api/v1/platform-admin/settings"): "test_platform_admin_authorization",
}


def _iter_api_routes(app: FastAPI) -> list[tuple[str, APIRoute]]:
    found: list[tuple[str, APIRoute]] = []

    def walk(routes: list[object], prefix: str) -> None:
        for route in routes:
            if isinstance(route, APIRoute):
                path = route.path
                if not path.startswith("/"):
                    path = "/" + path
                found.append((prefix + path, route))
                continue
            original = getattr(route, "original_router", None)
            context = getattr(route, "include_context", None)
            if original is None or context is None:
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


def test_unsafe_routes_require_csrf_or_are_explicitly_exempt() -> None:
    app = create_app(build_settings())
    api_routes = [
        (path, route) for path, route in _iter_api_routes(app) if path.startswith("/api/v1")
    ]
    assert api_routes
    for path, route in api_routes:
        methods = route.methods or set()
        if not methods & UNSAFE_METHODS:
            continue
        names = _dependency_names(route)
        if path in CSRF_EXEMPT_PATHS:
            assert "require_csrf" not in names and "require_platform_csrf" not in names, path
        else:
            assert "require_csrf" in names or "require_platform_csrf" in names, path


def test_new_api_routes_are_auth_or_have_an_isolation_test() -> None:
    import tests.integration.test_alerts as alerts_tests
    import tests.integration.test_catalog as catalog_tests
    import tests.integration.test_explanations as explanation_tests
    import tests.integration.test_fx as fx_tests
    import tests.integration.test_identity as identity_tests
    import tests.integration.test_inventory as inventory_tests
    import tests.integration.test_notifications_delivery as notifications_tests
    import tests.integration.test_onboarding as onboarding_tests
    import tests.integration.test_orders as orders_tests
    import tests.integration.test_risk as risk_tests
    import tests.integration.test_sales as sales_tests
    import tests.integration.test_platform_admin as platform_admin_tests
    import tests.integration.test_stage14_security_ops as stage14_tests

    modules = (
        identity_tests,
        catalog_tests,
        inventory_tests,
        onboarding_tests,
        sales_tests,
        orders_tests,
        risk_tests,
        fx_tests,
        alerts_tests,
        explanation_tests,
        notifications_tests,
        stage14_tests,
        platform_admin_tests,
    )
    app = create_app(build_settings())
    api_routes = [
        (path, route) for path, route in _iter_api_routes(app) if path.startswith("/api/v1")
    ]
    assert api_routes
    for path, route in api_routes:
        if path.startswith("/api/v1/auth/"):
            continue
        for method in route.methods or set():
            if method in {"HEAD", "OPTIONS"}:
                continue
            test_name = ISOLATION_TESTS.get((method, path))
            assert test_name is not None, f"{method} {path} has no isolation test"
            assert any(hasattr(module, test_name) for module in modules), test_name


def test_argon2_defaults_match_the_rfc9106_low_memory_profile() -> None:
    settings = build_settings()
    assert settings.argon2_time_cost == 3
    assert settings.argon2_memory_cost == 65536
    assert settings.argon2_parallelism == 4
    assert settings.password_reset_ttl_minutes == 30
