"""SMTP provider behaviour with mocked aiosmtplib (no real network)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiosmtplib
import pytest

from supplymind.modules.notifications.provider import (
    DisabledEmailProvider,
    EmailDeliveryDisabledError,
    EmailDeliveryError,
    OutboundEmail,
)
from supplymind.modules.notifications.smtp import SmtpEmailProvider, build_email_provider
from tests.support import build_settings


def _message() -> OutboundEmail:
    return OutboundEmail(
        to_address="ops@example.com",
        subject="test",
        text_body="plain",
        html_body="<p>html</p>",
        from_address="supplymind@localhost",
        from_name="SupplyMind",
    )


@pytest.mark.asyncio
async def test_disabled_provider_fails_closed() -> None:
    with pytest.raises(EmailDeliveryDisabledError):
        await DisabledEmailProvider().send(_message())


def test_build_provider_disabled_when_smtp_not_enabled() -> None:
    settings = build_settings(smtp_host="localhost", smtp_from="a@b.co", smtp_enabled=False)
    assert isinstance(build_email_provider(settings), DisabledEmailProvider)


def test_build_provider_disabled_when_host_missing() -> None:
    settings = build_settings(smtp_enabled=True, smtp_host=None, smtp_from="a@b.co")
    assert isinstance(build_email_provider(settings), DisabledEmailProvider)


def test_resolved_tls_modes() -> None:
    assert build_settings(smtp_use_tls=False).resolved_smtp_tls_mode() == "none"
    assert build_settings(smtp_use_tls=True).resolved_smtp_tls_mode() == "starttls"
    assert (
        build_settings(smtp_use_tls=True, smtp_tls_mode="implicit").resolved_smtp_tls_mode()
        == "implicit"
    )


@pytest.mark.asyncio
async def test_smtp_success_persists_provider_id() -> None:
    settings = build_settings(
        smtp_enabled=True,
        smtp_host="mailpit",
        smtp_port=1025,
        smtp_from="supplymind@localhost",
        smtp_tls_mode="none",
    )
    client = MagicMock()
    client.connect = AsyncMock()
    client.login = AsyncMock()
    client.send_message = AsyncMock(return_value=({"ops@example.com": (250, "ok-id")}, "ok"))
    client.quit = AsyncMock()
    with patch("supplymind.modules.notifications.smtp.aiosmtplib.SMTP", return_value=client):
        result = await SmtpEmailProvider(settings).send(_message())
    assert result.provider_message_id == "ok-id"
    client.connect.assert_awaited()
    client.quit.assert_awaited()


@pytest.mark.asyncio
async def test_smtp_auth_failure() -> None:
    settings = build_settings(
        smtp_enabled=True,
        smtp_host="smtp.example.com",
        smtp_from="a@b.co",
        smtp_username="u",
        smtp_password="p",
        smtp_tls_mode="starttls",
    )
    client = MagicMock()
    client.connect = AsyncMock()
    client.login = AsyncMock(side_effect=aiosmtplib.errors.SMTPAuthenticationError(535, "no"))
    client.quit = AsyncMock()
    with patch("supplymind.modules.notifications.smtp.aiosmtplib.SMTP", return_value=client):
        with pytest.raises(EmailDeliveryError) as caught:
            await SmtpEmailProvider(settings).send(_message())
    assert caught.value.code == "smtp_auth_failed"
    assert caught.value.transient is False


@pytest.mark.asyncio
async def test_smtp_connection_failure() -> None:
    settings = build_settings(
        smtp_enabled=True,
        smtp_host="smtp.example.com",
        smtp_from="a@b.co",
        smtp_tls_mode="none",
    )
    client = MagicMock()
    client.connect = AsyncMock(side_effect=aiosmtplib.errors.SMTPConnectError("down"))
    client.quit = AsyncMock()
    with patch("supplymind.modules.notifications.smtp.aiosmtplib.SMTP", return_value=client):
        with pytest.raises(EmailDeliveryError) as caught:
            await SmtpEmailProvider(settings).send(_message())
    assert caught.value.code == "smtp_connection_failed"
    assert caught.value.transient is True


@pytest.mark.asyncio
async def test_smtp_timeout() -> None:
    settings = build_settings(
        smtp_enabled=True,
        smtp_host="smtp.example.com",
        smtp_from="a@b.co",
        smtp_tls_mode="none",
        smtp_timeout_s=1,
    )
    client = MagicMock()
    client.connect = AsyncMock(side_effect=aiosmtplib.errors.SMTPTimeoutError("slow"))
    client.quit = AsyncMock()
    with patch("supplymind.modules.notifications.smtp.aiosmtplib.SMTP", return_value=client):
        with pytest.raises(EmailDeliveryError) as caught:
            await SmtpEmailProvider(settings).send(_message())
    assert caught.value.code == "smtp_timeout"


@pytest.mark.asyncio
async def test_smtp_unconfigured_provider_raises() -> None:
    settings = build_settings(smtp_enabled=False, smtp_host="localhost", smtp_from="a@b.co")
    with pytest.raises(EmailDeliveryDisabledError):
        await SmtpEmailProvider(settings).send(_message())


@pytest.mark.asyncio
async def test_smtp_incomplete_auth_is_permanent() -> None:
    settings = build_settings(
        smtp_enabled=True,
        smtp_host="smtp.example.com",
        smtp_from="a@b.co",
        smtp_username="only-user",
        smtp_tls_mode="starttls",
    )
    with pytest.raises(EmailDeliveryError) as caught:
        await SmtpEmailProvider(settings).send(_message())
    assert caught.value.code == "smtp_auth_incomplete"


def test_tls_kwargs_passed_to_client() -> None:
    settings = build_settings(
        smtp_enabled=True,
        smtp_host="smtp.example.com",
        smtp_port=465,
        smtp_from="a@b.co",
        smtp_tls_mode="implicit",
    )
    captured: dict[str, Any] = {}

    def _factory(**kwargs: Any) -> MagicMock:
        captured.update(kwargs)
        client = MagicMock()
        client.connect = AsyncMock()
        client.send_message = AsyncMock(return_value=("ok", None))
        client.quit = AsyncMock()
        return client

    with patch("supplymind.modules.notifications.smtp.aiosmtplib.SMTP", side_effect=_factory):
        import asyncio

        asyncio.run(SmtpEmailProvider(settings).send(_message()))
    assert captured["use_tls"] is True
    assert captured["start_tls"] is False
