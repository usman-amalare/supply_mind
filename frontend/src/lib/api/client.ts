import { CSRF_HEADER_NAME, getApiBaseUrl } from "./config";
import { clearCsrfToken, getCsrfToken, setCsrfToken } from "./csrf";
import { ApiError, isErrorEnvelope, parseRetryAfter } from "./errors";

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export type ApiRequestOptions = {
  method?: HttpMethod;
  body?: unknown;
  /**
   * CSRF for cookie-authenticated unsafe methods.
   * Default: attach CSRF for non-GET. Pass `false` for public auth routes.
   * Never auto-retries mutations after CSRF failure.
   */
  csrf?: boolean;
  signal?: AbortSignal;
  headers?: Record<string, string>;
};

type FetchLike = typeof fetch;

/** Injectable for unit tests. Defaults to global fetch. */
let fetchImpl: FetchLike = globalThis.fetch.bind(globalThis);

export function setFetchImplForTests(impl: FetchLike | null): void {
  fetchImpl = impl ?? globalThis.fetch.bind(globalThis);
}

function isUnsafe(method: HttpMethod): boolean {
  return method !== "GET";
}

function isFormDataBody(body: unknown): body is FormData {
  return typeof FormData !== "undefined" && body instanceof FormData;
}

async function readBody(response: Response): Promise<unknown> {
  if (response.status === 204 || response.status === 205) {
    return undefined;
  }
  const text = await response.text();
  if (!text) return undefined;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

/**
 * Central HTTP client for the FastAPI backend.
 * Always sends credentials (session cookie). Never stores the session token in JS.
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const method: HttpMethod = options.method ?? "GET";
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...options.headers,
  };

  let body: BodyInit | undefined;
  if (options.body !== undefined) {
    if (isFormDataBody(options.body)) {
      // Browser sets multipart Content-Type + boundary — do not force application/json.
      body = options.body;
      delete headers["Content-Type"];
    } else {
      headers["Content-Type"] = headers["Content-Type"] ?? "application/json";
      body = JSON.stringify(options.body);
    }
  }

  const needsCsrf = options.csrf === true || (options.csrf !== false && isUnsafe(method));
  if (needsCsrf) {
    const token = getCsrfToken();
    if (!token) {
      throw new ApiError({
        status: 0,
        code: "csrf_missing",
        message: "CSRF token is not available. Sign in again or refresh the session.",
      });
    }
    headers[CSRF_HEADER_NAME] = token;
  }

  let baseUrl: string;
  try {
    baseUrl = getApiBaseUrl();
  } catch (cause) {
    throw new ApiError({
      status: 0,
      code: "config_error",
      message: cause instanceof Error ? cause.message : "API base URL is not configured",
    });
  }

  const url = `${baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
  let response: Response;
  try {
    response = await fetchImpl(url, {
      method,
      headers,
      body,
      credentials: "include",
      signal: options.signal,
    });
  } catch (cause) {
    throw new ApiError({
      status: 0,
      code: "network_error",
      message: cause instanceof Error ? cause.message : "Network request failed",
    });
  }

  const payload = await readBody(response);

  if (!response.ok) {
    if (response.status === 401) {
      clearCsrfToken();
    }
    // CSRF failures clear the in-memory token so the next bootstrap can rotate.
    // Callers must not auto-retry non-idempotent mutations.
    if (
      response.status === 403 &&
      isErrorEnvelope(payload) &&
      payload.error.code === "csrf_invalid"
    ) {
      clearCsrfToken();
    }

    if (isErrorEnvelope(payload)) {
      throw new ApiError({
        status: response.status,
        code: payload.error.code,
        message: payload.error.message,
        requestId: payload.error.request_id,
        details: payload.error.details,
        retryAfterSeconds: parseRetryAfter(response.headers.get("Retry-After")),
      });
    }
    throw new ApiError({
      status: response.status,
      code: "http_error",
      message: `Request failed with status ${response.status}`,
      retryAfterSeconds: parseRetryAfter(response.headers.get("Retry-After")),
    });
  }

  if (
    payload &&
    typeof payload === "object" &&
    "csrf_token" in payload &&
    typeof (payload as { csrf_token: unknown }).csrf_token === "string"
  ) {
    setCsrfToken((payload as { csrf_token: string }).csrf_token);
  }

  return payload as T;
}
