import { getCurrentUser, logout as logoutRequest, refreshCsrf } from "./auth";
import { clearCsrfToken, getCsrfToken, setCsrfToken } from "./csrf";
import { ApiError, isUnauthenticatedError, isWorkspaceUnavailableError } from "./errors";
import type { AuthResponse, UserView, WorkspaceView } from "./types";
import { getWorkspace } from "./workspace";

export type SessionSnapshot =
  | { status: "loading" }
  | { status: "unauthenticated" }
  | { status: "workspace_unavailable"; user: UserView; message: string }
  | { status: "ready"; user: UserView; workspace: WorkspaceView }
  | { status: "error"; message: string };

export function clearClientSession(): void {
  clearCsrfToken();
}

/** Apply CSRF from a successful register or login response (session cookie is HttpOnly). */
export function applyAuthResponse(response: AuthResponse): void {
  setCsrfToken(response.csrf_token);
}

/**
 * Bootstrap protected-workspace session after a full page load or navigation into /app.
 * Order: me → CSRF rotate → workspace. Does not retry failed mutations.
 */
export async function bootstrapSession(): Promise<SessionSnapshot> {
  let user: UserView;
  try {
    user = await getCurrentUser();
  } catch (error) {
    clearClientSession();
    if (isUnauthenticatedError(error)) {
      return { status: "unauthenticated" };
    }
    return {
      status: "error",
      message:
        error instanceof ApiError
          ? error.message
          : "Could not verify your session. Check that the API is reachable.",
    };
  }

  try {
    await refreshCsrf();
  } catch (error) {
    clearClientSession();
    if (isUnauthenticatedError(error)) {
      return { status: "unauthenticated" };
    }
    return {
      status: "error",
      message:
        error instanceof ApiError
          ? error.message
          : "Could not refresh the CSRF token for this session.",
    };
  }

  if (!getCsrfToken()) {
    clearClientSession();
    return {
      status: "error",
      message: "CSRF token was not issued. Sign in again.",
    };
  }

  try {
    const workspace = await getWorkspace();
    return { status: "ready", user, workspace };
  } catch (error) {
    if (isUnauthenticatedError(error)) {
      clearClientSession();
      return { status: "unauthenticated" };
    }
    if (isWorkspaceUnavailableError(error)) {
      return {
        status: "workspace_unavailable",
        user,
        message:
          error instanceof ApiError
            ? error.message
            : "Workspace access is not available for this account.",
      };
    }
    return {
      status: "error",
      message:
        error instanceof ApiError
          ? error.message
          : "Could not load your workspace.",
    };
  }
}

/**
 * Logout: revoke server session when possible, always clear client auth UI state.
 * Returns whether the server confirmed revocation.
 */
export async function endSession(): Promise<{ revoked: boolean; errorMessage?: string }> {
  try {
    await logoutRequest();
    clearClientSession();
    return { revoked: true };
  } catch (error) {
    clearClientSession();
    return {
      revoked: false,
      errorMessage:
        error instanceof ApiError
          ? error.message
          : "Sign-out request failed. Local session state was cleared.",
    };
  }
}
