"""Workspace notification-recipient verification (not account login email)."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.security import hash_token, new_token, token_matches
from supplymind.core.tenancy import TenantContext
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.identity.emails import normalize_email
from supplymind.modules.notifications import templates
from supplymind.modules.notifications.provider import (
    EmailDeliveryDisabledError,
    EmailDeliveryError,
    EmailProvider,
    OutboundEmail,
)
from supplymind.modules.notifications.repository import NotificationRepository
from supplymind.modules.notifications.smtp import build_email_provider
from supplymind.modules.workspaces.models import Workspace

_logger = logging.getLogger("supplymind.notifications.verification")


class RecipientVerificationService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        settings: Settings,
        actor_id: UUID,
        request_id: str | None = None,
        provider: EmailProvider | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = NotificationRepository(session, tenant)
        self._clock = clock
        self._settings = settings
        self._actor_id = actor_id
        self._request_id = request_id
        self._audit = AuditRepository(session)
        self._provider = provider if provider is not None else build_email_provider(settings)

    def sync_recipients(self, emails: list[str]) -> None:
        self._repo.sync_emails(emails)

    def request_verification(self, email: str) -> None:
        try:
            canonical = normalize_email(email)
        except ValueError as exc:
            raise AppError(
                "validation_error",
                "Request validation failed",
                status_code=422,
                details={"field": "email"},
            ) from exc
        row = self._repo.get_recipient_for_update(canonical)
        if row is None:
            raise AppError(
                "recipient_not_configured",
                "Add this address to notification preferences before verifying.",
                status_code=404,
            )
        now = self._clock.now()
        raw = new_token()
        row.verification_token_hash = hash_token(raw)
        row.token_expires_at = now + timedelta(
            minutes=self._settings.email_verification_ttl_minutes
        )
        row.verified_at = None
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="notification_recipient_verification_requested",
            entity_type="notification_recipient",
            entity_id=row.id,
            before=None,
            after={"email": canonical},
            request_id=self._request_id,
        )
        self._session.commit()
        self._send_verification_mail(canonical, raw)

    def confirm_verification(self, *, email: str, token: str) -> None:
        try:
            canonical = normalize_email(email)
        except ValueError as exc:
            raise _invalid_token() from exc
        row = self._repo.get_recipient_for_update(canonical)
        now = self._clock.now()
        if (
            row is None
            or row.verification_token_hash is None
            or row.token_expires_at is None
            or row.token_expires_at <= now
            or not token_matches(token, row.verification_token_hash)
        ):
            raise _invalid_token()
        row.verified_at = now
        row.verification_token_hash = None
        row.token_expires_at = None
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="notification_recipient_verified",
            entity_type="notification_recipient",
            entity_id=row.id,
            before=None,
            after={"email": canonical},
            request_id=self._request_id,
        )
        self._session.commit()

    def is_verified(self, email: str) -> bool:
        try:
            canonical = normalize_email(email)
        except ValueError:
            return False
        row = self._repo.get_recipient(canonical)
        return row is not None and row.verified_at is not None

    def _send_verification_mail(self, email: str, raw_token: str) -> None:
        workspace = self._session.get(Workspace, self._tenant.workspace_id)
        name = workspace.name if workspace is not None else "workspace"
        base = self._settings.public_app_base_url()
        verify_url = None
        if base:
            verify_url = (
                f"{base.rstrip('/')}/verify-notification-email?email={email}&token={raw_token}"
            )
        rendered = templates.email_verification(
            workspace_name=name, verify_url=verify_url, token=raw_token
        )
        if not self._settings.smtp_from:
            _logger.warning("verification email skipped code=smtp_from_missing")
            return
        message = OutboundEmail(
            to_address=email,
            subject=rendered.subject,
            text_body=rendered.text_body,
            html_body=rendered.html_body,
            from_address=self._settings.smtp_from,
            from_name=self._settings.smtp_from_name,
        )
        try:
            asyncio.run(self._provider.send(message))
        except EmailDeliveryDisabledError:
            _logger.warning("verification email skipped code=smtp_disabled")
        except EmailDeliveryError as exc:
            _logger.warning("verification email failed code=%s", exc.code)


def _invalid_token() -> AppError:
    return AppError(
        "invalid_verification_token",
        "Verification token is invalid or expired.",
        status_code=400,
    )
