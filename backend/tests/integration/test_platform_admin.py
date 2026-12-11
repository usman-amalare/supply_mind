"""Platform-admin authorization, suspension, and audit tests."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import select

from supplymind.modules.identity.models import User
from tests.integration.test_identity import (
    _as,
    _register,
    db_session,
    make_client,
)


def _promote(database_url: str, email: str) -> None:
    with db_session(database_url) as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.is_platform_admin = True


def test_platform_admin_authorization(database_url: str) -> None:
    """Workspace owners are denied; platform admins can read and mutate safely."""
    with make_client(database_url) as (client, _clock):
        owner_body, owner_cookie = _register(client, email=f"owner-{uuid4()}@example.com")
        admin_body, admin_cookie = _register(client, email=f"admin-{uuid4()}@example.com")
        admin_email = str(admin_body["user"]["email"])
        _promote(database_url, admin_email)

        # Owner cannot access platform admin
        _as(client, owner_cookie)
        denied = client.get("/api/v1/platform-admin/me")
        assert denied.status_code == 403, denied.text
        assert denied.json()["error"]["code"] == "forbidden"

        # Unauthenticated
        client.cookies.clear()
        assert client.get("/api/v1/platform-admin/overview").status_code == 401

        # Admin can access
        _as(client, admin_cookie)
        me = client.get("/api/v1/platform-admin/me")
        assert me.status_code == 200, me.text
        assert me.json()["email"] == admin_email
        assert "platform.workspaces.manage" in me.json()["permissions"]
        assert "password" not in me.text.lower()
        assert "$argon2" not in me.text

        overview = client.get("/api/v1/platform-admin/overview")
        assert overview.status_code == 200, overview.text
        body = overview.json()
        assert body["workspaces_total"] >= 2
        assert "ops_token" not in overview.text.lower()

        workspaces = client.get("/api/v1/platform-admin/workspaces")
        assert workspaces.status_code == 200
        items = workspaces.json()["items"]
        target = next(w for w in items if w["owner_email"] != admin_email)
        workspace_id = target["id"]

        csrf_resp = client.get("/api/v1/auth/csrf")
        assert csrf_resp.status_code == 200, csrf_resp.text
        csrf = csrf_resp.json()["csrf_token"]

        # Owner still blocked from tenant APIs after we suspend their workspace
        suspend = client.post(
            f"/api/v1/platform-admin/workspaces/{workspace_id}/suspend",
            json={"reason": "policy violation test"},
            headers={"X-CSRF-Token": csrf},
        )
        assert suspend.status_code == 200, suspend.text
        assert suspend.json()["suspended_at"] is not None

        _as(client, owner_cookie)
        blocked = client.get("/api/v1/workspace")
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "workspace_suspended"

        # Admin can still use platform APIs
        _as(client, admin_cookie)
        csrf_resp = client.get("/api/v1/auth/csrf")
        csrf = csrf_resp.json()["csrf_token"]
        reactivate = client.post(
            f"/api/v1/platform-admin/workspaces/{workspace_id}/reactivate",
            json={"reason": "cleared for test"},
            headers={"X-CSRF-Token": csrf},
        )
        assert reactivate.status_code == 200, reactivate.text
        assert reactivate.json()["suspended_at"] is None

        # User suspend + session revoke
        owner_id = owner_body["user"]["id"]
        sus_user = client.post(
            f"/api/v1/platform-admin/users/{owner_id}/suspend",
            json={"reason": "abuse test"},
            headers={"X-CSRF-Token": csrf},
        )
        assert sus_user.status_code == 200, sus_user.text
        assert sus_user.json()["is_active"] is False

        _as(client, owner_cookie)
        assert client.get("/api/v1/auth/me").status_code == 401

        # Settings never expose secrets
        _as(client, admin_cookie)
        settings = client.get("/api/v1/platform-admin/settings")
        assert settings.status_code == 200
        text = settings.text.lower()
        assert "api_key" not in text
        assert "password" not in text
        assert settings.json()["ops_token_configured"] in {True, False}

        health = client.get("/api/v1/platform-admin/health")
        assert health.status_code == 200
        assert health.json()["database"] == "ok"

        jobs = client.get("/api/v1/platform-admin/jobs/summary")
        assert jobs.status_code == 200

        audit = client.get("/api/v1/platform-admin/audit-logs")
        assert audit.status_code == 200
        actions = {row["action"] for row in audit.json()["items"]}
        assert "platform.workspace_suspended" in actions

        usage = client.get("/api/v1/platform-admin/ai-usage")
        assert usage.status_code == 200
