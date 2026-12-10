"""Current-workspace company profile and settings surface."""

from __future__ import annotations

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from supplymind.core.errors import AppError
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import RiskFactor
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.catalog.values import optional_text, required_text
from supplymind.modules.identity.emails import normalize_email
from supplymind.modules.identity.schemas import WorkspaceView
from supplymind.modules.workspaces.models import Workspace
from supplymind.modules.workspaces.repository import WorkspaceRepository
from supplymind.modules.workspaces.schemas import (
    NotificationPrefs,
    WorkspacePatch,
    WorkspaceSettingsPatch,
    WorkspaceSettingsView,
)

_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)

_RISK_ORDER = (
    RiskFactor.VENDOR_RELIABILITY,
    RiskFactor.FX_RATE,
    RiskFactor.SEASONALITY,
)


class WorkspaceService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        actor_id: UUID,
        request_id: str | None,
    ) -> None:
        self._session = session
        self._repo = WorkspaceRepository(session, tenant)
        self._audit = AuditRepository(session)
        self._actor_id = actor_id
        self._request_id = request_id
        self._tenant = tenant

    def get_workspace(self) -> WorkspaceView:
        workspace = self._repo.get_workspace()
        if workspace is None:
            raise _NOT_FOUND
        return _workspace_view(workspace)

    def update_workspace(self, body: WorkspacePatch) -> WorkspaceView:
        workspace = self._repo.get_workspace()
        if workspace is None:
            raise _NOT_FOUND
        before: dict[str, object] = {
            "name": workspace.name,
            "industry": workspace.industry,
            "size_band": workspace.size_band,
        }
        if "name" in body.model_fields_set:
            if body.name is None:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "name"},
                )
            try:
                workspace.name = required_text(body.name, 200)
            except ValueError as exc:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "name"},
                ) from exc
        if "industry" in body.model_fields_set:
            try:
                workspace.industry = optional_text(body.industry, 120)
            except ValueError as exc:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "industry"},
                ) from exc
        if "size_band" in body.model_fields_set:
            try:
                workspace.size_band = optional_text(body.size_band, 64)
            except ValueError as exc:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "size_band"},
                ) from exc
        after: dict[str, object] = {
            "name": workspace.name,
            "industry": workspace.industry,
            "size_band": workspace.size_band,
        }
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="workspace_updated",
            entity_type="workspace",
            entity_id=workspace.id,
            before=before,
            after=after,
            request_id=self._request_id,
        )
        self._session.commit()
        return self.get_workspace()

    def get_settings(self) -> WorkspaceSettingsView:
        row = self._repo.get_settings()
        if row is None:
            raise _NOT_FOUND
        return WorkspaceSettingsView(
            notification_prefs=_read_prefs(row.notification_prefs),
            enabled_risk_factors=_read_risk_factors(row.enabled_risk_factors),
            fx_delay_beta=row.fx_delay_beta,
            fx_rate_type=row.fx_rate_type,
        )

    def update_settings(self, body: WorkspaceSettingsPatch) -> WorkspaceSettingsView:
        current = self._repo.get_settings()
        if current is None:
            raise _NOT_FOUND
        before = {
            "recipient_emails": _read_prefs(current.notification_prefs).recipient_emails,
            "cooldown_hours": _read_prefs(current.notification_prefs).cooldown_hours,
            "enabled_risk_factors": [
                item.value for item in _read_risk_factors(current.enabled_risk_factors)
            ],
            "fx_delay_beta": (
                None if current.fx_delay_beta is None else format(current.fx_delay_beta, "f")
            ),
            "fx_rate_type": current.fx_rate_type,
        }
        after = dict(before)
        if "notification_prefs" in body.model_fields_set:
            if body.notification_prefs is None:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "notification_prefs"},
                )
            emails = _recipients(body.notification_prefs.recipient_emails)
            stored = {
                "recipient_emails": emails,
                "cooldown_hours": body.notification_prefs.cooldown_hours,
            }
            updated = self._repo.replace_notification_prefs(stored)
            if updated is None:
                raise _NOT_FOUND
            from supplymind.modules.notifications.repository import NotificationRepository

            NotificationRepository(self._session, self._tenant).sync_emails(emails)
            after["recipient_emails"] = emails
            after["cooldown_hours"] = body.notification_prefs.cooldown_hours
        if "enabled_risk_factors" in body.model_fields_set:
            if body.enabled_risk_factors is None:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "enabled_risk_factors"},
                )
            factors = _normalize_risk_factors(body.enabled_risk_factors)
            factor_values = [item.value for item in factors]
            updated = self._repo.replace_enabled_risk_factors(factor_values)
            if updated is None:
                raise _NOT_FOUND
            after["enabled_risk_factors"] = factor_values
        if "fx_delay_beta" in body.model_fields_set or "fx_rate_type" in body.model_fields_set:
            updated = self._repo.set_fx_assumptions(
                fx_delay_beta=body.fx_delay_beta,
                fx_rate_type=body.fx_rate_type,
                update_beta="fx_delay_beta" in body.model_fields_set,
                update_rate_type="fx_rate_type" in body.model_fields_set,
            )
            if updated is None:
                raise _NOT_FOUND
            if "fx_delay_beta" in body.model_fields_set:
                after["fx_delay_beta"] = (
                    None if body.fx_delay_beta is None else format(body.fx_delay_beta, "f")
                )
            if "fx_rate_type" in body.model_fields_set:
                after["fx_rate_type"] = body.fx_rate_type
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="workspace_settings_updated",
            entity_type="workspace_settings",
            entity_id=current.id,
            before=before,
            after=after,
            request_id=self._request_id,
        )
        self._session.commit()
        return self.get_settings()


def _workspace_view(workspace: Workspace) -> WorkspaceView:
    return WorkspaceView(
        id=workspace.id,
        name=workspace.name,
        industry=workspace.industry,
        size_band=workspace.size_band,
        timezone=workspace.timezone,
        currency=workspace.currency,
        onboarding_step=workspace.onboarding_step.value,
        onboarding_completed_at=workspace.onboarding_completed_at,
    )


def _normalize_risk_factors(values: list[RiskFactor]) -> list[RiskFactor]:
    selected = set(values)
    return [factor for factor in _RISK_ORDER if factor in selected]


def _read_risk_factors(raw: object) -> list[RiskFactor]:
    if not isinstance(raw, list):
        raise _NOT_FOUND
    selected: set[RiskFactor] = set()
    for item in raw:
        if not isinstance(item, str):
            raise _NOT_FOUND
        try:
            selected.add(RiskFactor(item))
        except ValueError as exc:
            raise _NOT_FOUND from exc
    return [factor for factor in _RISK_ORDER if factor in selected]


def _recipients(values: list[str]) -> list[str]:
    seen: list[str] = []
    for value in values:
        try:
            email = normalize_email(value)
        except ValueError:
            raise AppError(
                "validation_error",
                "Request validation failed",
                status_code=422,
                details={"field": "recipient_emails"},
            ) from None
        if email not in seen:
            seen.append(email)
    return seen


def _read_prefs(raw: object) -> NotificationPrefs:
    if not isinstance(raw, dict):
        raise _NOT_FOUND
    emails = raw.get("recipient_emails")
    hours = raw.get("cooldown_hours")
    if not isinstance(emails, list) or not all(isinstance(item, str) for item in emails):
        raise _NOT_FOUND
    if type(hours) is not int:
        raise _NOT_FOUND
    try:
        return NotificationPrefs(recipient_emails=list(emails), cooldown_hours=hours)
    except ValidationError:
        raise _NOT_FOUND from None
