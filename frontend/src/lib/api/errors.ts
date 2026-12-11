import type { ErrorBody, ErrorEnvelope } from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: ErrorBody["details"];
  readonly retryAfterSeconds: number | null;

  constructor(args: {
    status: number;
    message: string;
    code?: string;
    requestId?: string | null;
    details?: ErrorBody["details"];
    retryAfterSeconds?: number | null;
  }) {
    super(args.message);
    this.name = "ApiError";
    this.status = args.status;
    this.code = args.code ?? "unknown_error";
    this.requestId = args.requestId ?? null;
    this.details = args.details ?? null;
    this.retryAfterSeconds = args.retryAfterSeconds ?? null;
  }
}

export function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (!value || typeof value !== "object") return false;
  const error = (value as ErrorEnvelope).error;
  return Boolean(error && typeof error.message === "string" && typeof error.code === "string");
}

export function parseRetryAfter(header: string | null): number | null {
  if (!header) return null;
  const seconds = Number(header);
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : null;
}

export function isUnauthenticatedError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

/** Backend `require_csrf` raises 403 `csrf_invalid`. */
export function isCsrfError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403 && error.code === "csrf_invalid";
}

export function isWorkspaceUnavailableError(error: unknown): boolean {
  return (
    error instanceof ApiError && error.status === 403 && error.code === "workspace_unavailable"
  );
}

/** Flatten API validation `details` for form display. */
export function formatApiErrorMessage(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError)) {
    return fallback;
  }
  const parts: string[] = [error.message];
  if (Array.isArray(error.details)) {
    for (const issue of error.details) {
      if (issue && typeof issue === "object" && "msg" in issue) {
        const loc = Array.isArray(issue.loc) ? issue.loc.join(".") : "";
        parts.push(loc ? `${loc}: ${issue.msg}` : String(issue.msg));
      }
    }
  } else if (error.details && typeof error.details === "object") {
    for (const [key, value] of Object.entries(error.details)) {
      parts.push(`${key}: ${value}`);
    }
  }
  return parts.join(" ");
}
