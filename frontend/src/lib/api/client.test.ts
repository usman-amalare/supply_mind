import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiRequest, setFetchImplForTests } from "./client";
import { clearCsrfToken, getCsrfToken, setCsrfToken } from "./csrf";
import { ApiError, formatApiErrorMessage, isCsrfError } from "./errors";
import { bootstrapSession, endSession } from "./session";

const API = "http://127.0.0.1:8000";

function jsonResponse(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

describe("apiRequest", () => {
  beforeEach(() => {
    process.env.NEXT_PUBLIC_API_BASE_URL = API;
    clearCsrfToken();
  });

  afterEach(() => {
    setFetchImplForTests(null);
    clearCsrfToken();
  });

  it("includes credentials on every request", async () => {
    const fetchMock = vi.fn(async () => jsonResponse(200, { id: "1", email: "a@b.co" }));
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    await apiRequest("/api/v1/auth/me", { method: "GET", csrf: false });

    expect(fetchMock).toHaveBeenCalledOnce();
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.credentials).toBe("include");
  });

  it("attaches CSRF header on unsafe authenticated requests", async () => {
    setCsrfToken("csrf-test-token");
    const fetchMock = vi.fn(async () => new Response(null, { status: 204 }));
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    await apiRequest("/api/v1/auth/logout", { method: "POST", csrf: true });

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(headers.get("X-CSRF-Token")).toBe("csrf-test-token");
  });

  it("does not force JSON Content-Type for FormData bodies", async () => {
    setCsrfToken("csrf-form");
    const fetchMock = vi.fn(async () => jsonResponse(201, { id: "imp" }));
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    const form = new FormData();
    form.append("file", new Blob(["a,b\n"], { type: "text/csv" }), "sales.csv");

    await apiRequest("/api/v1/sales-imports", { method: "POST", body: form, csrf: true });

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(headers.get("Content-Type")).toBeNull();
    expect(init.body).toBe(form);
  });

  it("throws csrf_missing without retrying when token is absent", async () => {
    const fetchMock = vi.fn();
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    await expect(
      apiRequest("/api/v1/auth/logout", { method: "POST", csrf: true }),
    ).rejects.toMatchObject({ code: "csrf_missing" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("clears CSRF on csrf_invalid and does not auto-retry the mutation", async () => {
    setCsrfToken("stale");
    const fetchMock = vi.fn(async () =>
      jsonResponse(403, {
        error: {
          code: "csrf_invalid",
          message: "CSRF token is missing or invalid.",
          request_id: "r1",
        },
      }),
    );
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    await expect(
      apiRequest("/api/v1/auth/logout", { method: "POST", csrf: true }),
    ).rejects.toSatisfy((err: unknown) => isCsrfError(err));

    expect(fetchMock).toHaveBeenCalledOnce();
    expect(getCsrfToken()).toBeNull();
  });

  it("surfaces validation error details for forms", () => {
    const err = new ApiError({
      status: 422,
      code: "validation_error",
      message: "Request validation failed",
      details: [{ loc: ["body", "password"], msg: "String should have at least 10 characters", type: "string_too_short" }],
    });
    expect(formatApiErrorMessage(err, "fallback")).toContain("password");
    expect(formatApiErrorMessage(err, "fallback")).toContain("at least 10");
  });
});

describe("bootstrapSession and endSession", () => {
  beforeEach(() => {
    process.env.NEXT_PUBLIC_API_BASE_URL = API;
    clearCsrfToken();
  });

  afterEach(() => {
    setFetchImplForTests(null);
    clearCsrfToken();
  });

  it("recovers session and CSRF after a full reload sequence", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) {
        return jsonResponse(200, { id: "u1", email: "owner@example.com" });
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return jsonResponse(200, { csrf_token: "rotated-csrf" });
      }
      if (url.endsWith("/api/v1/workspace")) {
        return jsonResponse(200, {
          id: "w1",
          name: "Acme Trading",
          industry: null,
          size_band: null,
          timezone: "Africa/Lagos",
          currency: "NGN",
          onboarding_step: "company",
          onboarding_completed_at: null,
        });
      }
      return jsonResponse(500, { error: { code: "x", message: "unexpected", request_id: "r" } });
    });
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    const snapshot = await bootstrapSession();
    expect(snapshot.status).toBe("ready");
    if (snapshot.status === "ready") {
      expect(snapshot.user.email).toBe("owner@example.com");
      expect(snapshot.workspace.name).toBe("Acme Trading");
    }
    expect(getCsrfToken()).toBe("rotated-csrf");
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("returns unauthenticated on 401 without treating the user as signed in", async () => {
    const fetchMock = vi.fn(async () =>
      jsonResponse(401, {
        error: { code: "unauthenticated", message: "Authentication is required.", request_id: "r" },
      }),
    );
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    const snapshot = await bootstrapSession();
    expect(snapshot.status).toBe("unauthenticated");
    expect(getCsrfToken()).toBeNull();
  });

  it("loads workspace identity from the backend on success", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/me")) return jsonResponse(200, { id: "u1", email: "a@b.co" });
      if (url.endsWith("/csrf")) return jsonResponse(200, { csrf_token: "c1" });
      if (url.endsWith("/workspace")) {
        return jsonResponse(200, {
          id: "w1",
          name: "Backend Workspace",
          industry: "retail",
          size_band: "small",
          timezone: "Africa/Lagos",
          currency: "NGN",
          onboarding_step: "vendors",
          onboarding_completed_at: null,
        });
      }
      return jsonResponse(404, { error: { code: "not_found", message: "x", request_id: "r" } });
    });
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    const snapshot = await bootstrapSession();
    expect(snapshot.status).toBe("ready");
    if (snapshot.status === "ready") {
      expect(snapshot.workspace.name).toBe("Backend Workspace");
    }
  });

  it("clears frontend CSRF state on logout even when the server revoke fails", async () => {
    setCsrfToken("present");
    const fetchMock = vi.fn(async () =>
      jsonResponse(500, {
        error: { code: "internal_error", message: "Internal server error", request_id: "r" },
      }),
    );
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    const result = await endSession();
    expect(result.revoked).toBe(false);
    expect(getCsrfToken()).toBeNull();
  });

  it("reports revoked=true when logout succeeds", async () => {
    setCsrfToken("present");
    const fetchMock = vi.fn(async () => new Response(null, { status: 204 }));
    setFetchImplForTests(fetchMock as unknown as typeof fetch);

    const result = await endSession();
    expect(result.revoked).toBe(true);
    expect(getCsrfToken()).toBeNull();
  });
});
