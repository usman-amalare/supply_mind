import { apiRequest } from "./client";
import { clearCsrfToken, setCsrfToken } from "./csrf";
import type { AuthResponse, CsrfResponse, LoginRequest, RegisterRequest, UserView } from "./types";

/** Public: create owner account + workspace; sets session cookie and CSRF. */
export async function register(body: RegisterRequest): Promise<AuthResponse> {
  const result = await apiRequest<AuthResponse>("/api/v1/auth/register", {
    method: "POST",
    body,
    csrf: false,
  });
  setCsrfToken(result.csrf_token);
  return result;
}

/** Public: sign in; sets session cookie and CSRF. */
export async function login(body: LoginRequest): Promise<AuthResponse> {
  const result = await apiRequest<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    body,
    csrf: false,
  });
  setCsrfToken(result.csrf_token);
  return result;
}

/** Authenticated + CSRF: revoke current session and clear cookie. */
export async function logout(): Promise<void> {
  await apiRequest<void>("/api/v1/auth/logout", { method: "POST", csrf: true });
  clearCsrfToken();
}

/** Authenticated: current user from session cookie. */
export async function getCurrentUser(): Promise<UserView> {
  return apiRequest<UserView>("/api/v1/auth/me", { method: "GET", csrf: false });
}

/**
 * Authenticated: rotate CSRF token. Call after page reload when a session cookie exists.
 * Invalidates the previous CSRF value on the server.
 */
export async function refreshCsrf(): Promise<string> {
  const result = await apiRequest<CsrfResponse>("/api/v1/auth/csrf", {
    method: "GET",
    csrf: false,
  });
  setCsrfToken(result.csrf_token);
  return result.csrf_token;
}
