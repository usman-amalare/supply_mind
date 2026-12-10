"""Email provider abstraction. Credentials and bodies must never enter logs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OutboundEmail:
    to_address: str
    subject: str
    text_body: str
    html_body: str
    from_address: str
    from_name: str | None = None


@dataclass(frozen=True, slots=True)
class SendResult:
    provider_message_id: str | None = None


class EmailDeliveryError(Exception):
    """Base delivery failure. Message is a safe code, never a raw SMTP dump."""

    def __init__(self, code: str, *, transient: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.transient = transient


class EmailDeliveryDisabledError(EmailDeliveryError):
    def __init__(self) -> None:
        super().__init__("smtp_disabled", transient=False)


class EmailProvider(Protocol):
    async def send(self, message: OutboundEmail) -> SendResult: ...


class DisabledEmailProvider:
    async def send(self, message: OutboundEmail) -> SendResult:
        del message
        raise EmailDeliveryDisabledError()
