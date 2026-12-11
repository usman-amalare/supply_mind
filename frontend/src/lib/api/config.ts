/**
 * API base for browser fetch.
 *
 * Prefer empty / unset so requests go same-origin (`/api/v1/...`) through the
 * Next.js rewrite in `next.config.ts`. That keeps the session cookie first-party
 * (avoids localhost vs 127.0.0.1 SameSite breakage).
 *
 * If set to an absolute origin, that origin must be in backend FRONTEND_ORIGINS
 * and must match the page hostname (both localhost or both 127.0.0.1).
 * Never put secrets in NEXT_PUBLIC_* variables.
 */
export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (raw === undefined || raw.trim() === "") {
    return "";
  }
  return raw.trim().replace(/\/$/, "");
}

export const CSRF_HEADER_NAME = "X-CSRF-Token";
