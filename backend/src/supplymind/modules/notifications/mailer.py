"""Shared sync helpers for one-off emails (password reset, etc.)."""

from __future__ import annotations

import asyncio
import logging

from supplymind.config import Settings
from supplymind.modules.notifications import templates
from supplymind.modules.notifications.provider import (
    EmailDeliveryDisabledError,
    EmailDeliveryError,
    EmailProvider,
    OutboundEmail,
)
from supplymind.modules.notifications.smtp import build_email_provider

_logger = logging.getLogger("supplymind.notifications.mailer")


def send_password_reset_email(
    *,
    settings: Settings,
    to_address: str,
    raw_token: str,
    provider: EmailProvider | None = None,
) -> bool:
    """Deliver a password-reset email. Never logs the token. Returns True on accept."""
    if not settings.smtp_from:
        _logger.warning("password reset email skipped code=smtp_from_missing")
        return False
    base = settings.public_app_base_url()
    reset_url = None
    if base:
        reset_url = f"{base.rstrip('/')}/reset-password?token={raw_token}"
    rendered = templates.password_reset(
        reset_url=reset_url,
        token=raw_token,
        ttl_minutes=settings.password_reset_ttl_minutes,
    )
    message = OutboundEmail(
        to_address=to_address,
        subject=rendered.subject,
        text_body=rendered.text_body,
        html_body=rendered.html_body,
        from_address=settings.smtp_from,
        from_name=settings.smtp_from_name,
    )
    active = provider if provider is not None else build_email_provider(settings)
    try:
        asyncio.run(active.send(message))
        domain = to_address.rsplit("@", 1)[-1]
        _logger.info("password reset email accepted recipient_domain=%s", domain)
        return True
    except EmailDeliveryDisabledError:
        _logger.warning("password reset email skipped code=smtp_disabled")
        return False
    except EmailDeliveryError as exc:
        _logger.warning("password reset email failed code=%s", exc.code)
        return False
