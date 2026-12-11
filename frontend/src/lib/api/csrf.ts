/**
 * CSRF tokens are returned in JSON (register/login/GET csrf), not as session secrets.
 * Keep them in memory only — never localStorage. Session auth remains the HttpOnly cookie.
 */
let csrfToken: string | null = null;

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export function clearCsrfToken(): void {
  csrfToken = null;
}
