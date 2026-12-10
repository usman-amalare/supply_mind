"""HTML and plain-text email templates. No secrets or invented risk numbers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RenderedEmail:
    subject: str
    text_body: str
    html_body: str


def stockout_alert(
    *,
    workspace_name: str,
    product_label: str,
    severity: str,
    probability: str | None,
    app_url: str | None,
) -> RenderedEmail:
    subject = f"[SupplyMind] Stock-out risk ({severity}) — {product_label}"
    lines = [
        "SupplyMind alert",
        f"Workspace: {workspace_name}",
        f"Product: {product_label}",
        "Alert type: stock-out risk",
        f"Severity: {severity}",
    ]
    if probability is not None:
        lines.append(f"Verified stock-out probability: {probability}")
    lines.append("SupplyMind suggests; it does not place orders.")
    if app_url:
        lines.append(f"Open SupplyMind: {app_url}")
    return _render(subject, lines)


def reorder_alert(
    *,
    workspace_name: str,
    product_label: str,
    severity: str,
    app_url: str | None,
) -> RenderedEmail:
    subject = f"[SupplyMind] Reorder point reached — {product_label}"
    lines = [
        "SupplyMind alert",
        f"Workspace: {workspace_name}",
        f"Product: {product_label}",
        "Alert type: reorder point reached",
        f"Severity: {severity}",
        "SupplyMind suggests; it does not place orders.",
    ]
    if app_url:
        lines.append(f"Open SupplyMind: {app_url}")
    return _render(subject, lines)


def critical_escalation(
    *,
    workspace_name: str,
    product_label: str,
    from_severity: str,
    to_severity: str,
    probability: str | None,
    app_url: str | None,
) -> RenderedEmail:
    subject = f"[SupplyMind] Critical escalation — {product_label}"
    lines = [
        "SupplyMind alert",
        f"Workspace: {workspace_name}",
        f"Product: {product_label}",
        "Alert type: severity escalation",
        f"Severity: {from_severity} → {to_severity}",
    ]
    if probability is not None:
        lines.append(f"Verified stock-out probability: {probability}")
    lines.append("SupplyMind suggests; it does not place orders.")
    if app_url:
        lines.append(f"Open SupplyMind: {app_url}")
    return _render(subject, lines)


def escalation(
    *,
    workspace_name: str,
    product_label: str,
    from_severity: str,
    to_severity: str,
    probability: str | None,
    app_url: str | None,
) -> RenderedEmail:
    subject = f"[SupplyMind] Alert escalated ({to_severity}) — {product_label}"
    lines = [
        "SupplyMind alert",
        f"Workspace: {workspace_name}",
        f"Product: {product_label}",
        "Alert type: severity escalation",
        f"Severity: {from_severity} → {to_severity}",
    ]
    if probability is not None:
        lines.append(f"Verified stock-out probability: {probability}")
    lines.append("SupplyMind suggests; it does not place orders.")
    if app_url:
        lines.append(f"Open SupplyMind: {app_url}")
    return _render(subject, lines)


def email_verification(
    *,
    workspace_name: str,
    verify_url: str | None,
    token: str,
) -> RenderedEmail:
    subject = "[SupplyMind] Verify notification email"
    lines = [
        "SupplyMind",
        f"Workspace: {workspace_name}",
        "Confirm this address to receive alert notifications.",
        "If you did not request this, ignore the message.",
    ]
    if verify_url:
        lines.append(f"Verify: {verify_url}")
    else:
        lines.append(f"Verification token: {token}")
    return _render(subject, lines)


def password_reset(*, reset_url: str | None, token: str, ttl_minutes: int) -> RenderedEmail:
    subject = "[SupplyMind] Password reset"
    lines = [
        "SupplyMind",
        "A password reset was requested for this email.",
        f"This link expires in {ttl_minutes} minutes.",
        "If you did not request a reset, ignore this message.",
    ]
    if reset_url:
        lines.append(f"Reset: {reset_url}")
    else:
        lines.append(f"Reset token: {token}")
    return _render(subject, lines)


def _render(subject: str, lines: list[str]) -> RenderedEmail:
    text = "\n".join(lines) + "\n"
    paragraphs = "".join(f"<p>{_escape(line)}</p>" for line in lines)
    html = f"<!DOCTYPE html><html><body><h1>SupplyMind</h1>{paragraphs}</body></html>"
    return RenderedEmail(subject=subject, text_body=text, html_body=html)


def _escape(value: str) -> str:
    return (
        value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )
