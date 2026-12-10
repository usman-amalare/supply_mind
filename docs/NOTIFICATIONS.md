# Notification delivery (Stage 13)

**Status:** Implemented for SMTP delivery, verification, and password-reset mail. Live Mailpit or production SMTP acceptance is **Unverified** until an operator runs those checks outside CI.

## Configuration

| Variable | Role |
| --- | --- |
| `SMTP_ENABLED` | Must be `true` to send |
| `SMTP_HOST` / `SMTP_PORT` | Server (Mailpit: `localhost` / `1025` from host; `mailpit` from compose network) |
| `SMTP_FROM` / `SMTP_FROM_NAME` | Envelope sender |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | Optional auth |
| `SMTP_TLS_MODE` | `none` (Mailpit), `starttls`, `implicit` |
| `SMTP_USE_TLS` | Legacy; used only when `SMTP_TLS_MODE` unset |
| `SMTP_TIMEOUT_S` | Connect/send timeout |
| `EMAIL_VERIFICATION_TTL_MINUTES` | Recipient verification token TTL |

The app boots without SMTP. Disabled or incomplete config fails closed (no pretended send).

## Local Mailpit

```bash
docker compose -f deploy/dev/compose.yml up -d postgres mailpit
```

- SMTP: `localhost:1025`, TLS mode `none`, `SMTP_ENABLED=true`
- UI: http://localhost:8025
- Keep Mailpit out of production compose

## Delivery states

`pending_delivery` → `sending` → `sent`  
`pending_delivery` | `deferred` → `sending` → `deferred` (cooldown / transient / unverified / smtp_disabled)  
`sending` → `failed` (permanent or attempts exhausted)  
Stale `sending` recovers to `pending_delivery`.

Job type: `notification.deliver` with `{notification_id}`. Enqueued after the notification row commits. Risk recalculation does not wait on SMTP.

## Cooldown (§10.7)

Default 24 hours per **product**, based on last **sent** notification. Escalation to `critical` and opened-at-critical bypass. Other notifications are deferred with `cooldown_active`, not dropped. Concurrent workers use a product advisory lock. After cooldown, only due rows send; others re-defer to avoid a burst.

## Verification

`notification_recipients` is workspace-scoped and separate from `users.email_verified_at`. Unverified addresses cannot receive alert mail. API:

- `POST /api/v1/workspace/notification-recipients/verification-requests`
- `POST /api/v1/workspace/notification-recipients/verifications`

## Password reset

Uses the same SMTP provider. Responses never include tokens. Independent of alert cooldown.

## Exactly-once

Not guaranteed. A crash after SMTP acceptance and before `status=sent` may retry. Rows already `sent` are never resent.
