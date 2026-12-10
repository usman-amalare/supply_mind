"""SMTP EmailProvider using aiosmtplib. Never log credentials or message bodies."""

from __future__ import annotations

import logging
from email.message import EmailMessage
from email.utils import formataddr

import aiosmtplib

from supplymind.config import Settings
from supplymind.modules.notifications.provider import (
    DisabledEmailProvider,
    EmailDeliveryDisabledError,
    EmailDeliveryError,
    EmailProvider,
    OutboundEmail,
    SendResult,
)

_logger = logging.getLogger("supplymind.notifications.smtp")


class SmtpEmailProvider:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send(self, message: OutboundEmail) -> SendResult:
        if not self._settings.smtp_delivery_configured():
            raise EmailDeliveryDisabledError()
        assert self._settings.smtp_host is not None
        assert self._settings.smtp_from is not None

        envelope = EmailMessage()
        display = message.from_name or self._settings.smtp_from_name
        if display:
            envelope["From"] = formataddr((display, message.from_address))
        else:
            envelope["From"] = message.from_address
        envelope["To"] = message.to_address
        envelope["Subject"] = message.subject
        envelope.set_content(message.text_body)
        envelope.add_alternative(message.html_body, subtype="html")

        tls_mode = self._settings.resolved_smtp_tls_mode()
        use_tls = tls_mode == "implicit"
        start_tls = tls_mode == "starttls"
        username = self._settings.smtp_username
        password = (
            self._settings.smtp_password.get_secret_value()
            if self._settings.smtp_password is not None
            else None
        )
        if (username and not password) or (password and not username):
            raise EmailDeliveryError("smtp_auth_incomplete", transient=False)

        client = aiosmtplib.SMTP(
            hostname=self._settings.smtp_host,
            port=self._settings.smtp_port,
            timeout=self._settings.smtp_timeout_s,
            use_tls=use_tls,
            start_tls=start_tls,
        )
        try:
            await client.connect()
            if username and password:
                await client.login(username, password)
            response = await client.send_message(envelope)
        except EmailDeliveryError:
            raise
        except aiosmtplib.errors.SMTPAuthenticationError as exc:
            _logger.warning("smtp auth failed code=%s", type(exc).__name__)
            raise EmailDeliveryError("smtp_auth_failed", transient=False) from exc
        except (
            TimeoutError,
            aiosmtplib.errors.SMTPTimeoutError,
            aiosmtplib.errors.SMTPConnectTimeoutError,
            aiosmtplib.errors.SMTPReadTimeoutError,
        ) as exc:
            _logger.warning("smtp timeout")
            raise EmailDeliveryError("smtp_timeout", transient=True) from exc
        except (
            aiosmtplib.errors.SMTPConnectError,
            aiosmtplib.errors.SMTPServerDisconnected,
            ConnectionError,
            OSError,
        ) as exc:
            _logger.warning("smtp connection failed code=%s", type(exc).__name__)
            raise EmailDeliveryError("smtp_connection_failed", transient=True) from exc
        except aiosmtplib.errors.SMTPRecipientsRefused as exc:
            _logger.warning("smtp recipients refused")
            raise EmailDeliveryError("smtp_recipients_refused", transient=False) from exc
        except aiosmtplib.errors.SMTPException as exc:
            _logger.warning("smtp failure code=%s", type(exc).__name__)
            # Treat unknown SMTP errors as transient so bounded retries apply.
            raise EmailDeliveryError("smtp_error", transient=True) from exc
        except Exception as exc:
            _logger.warning("smtp unexpected failure code=%s", type(exc).__name__)
            raise EmailDeliveryError("smtp_unexpected", transient=True) from exc
        finally:
            try:
                await client.quit()
            except Exception:
                _logger.debug("smtp quit failed")

        message_id: str | None = None
        if isinstance(response, tuple) and len(response) >= 1:
            raw = response[0]
            if isinstance(raw, dict):
                # aiosmtplib may return recipient -> (code, message)
                for value in raw.values():
                    if isinstance(value, tuple) and len(value) >= 2:
                        message_id = str(value[1])[:255]
                        break
            elif raw is not None:
                message_id = str(raw)[:255]
        _logger.info("smtp accepted recipient_domain=%s", _domain(message.to_address))
        return SendResult(provider_message_id=message_id)


def build_email_provider(settings: Settings) -> EmailProvider:
    if not settings.smtp_delivery_configured():
        return DisabledEmailProvider()
    return SmtpEmailProvider(settings)


def _domain(address: str) -> str:
    if "@" not in address:
        return "unknown"
    return address.rsplit("@", 1)[-1]
