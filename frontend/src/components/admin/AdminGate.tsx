"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import {
  ApiError,
  clearClientSession,
  formatApiErrorMessage,
  getPlatformAdminMe,
  isUnauthenticatedError,
  platformAdminLogout,
  refreshPlatformCsrf,
  type PlatformAdminMe,
} from "@/lib/api";

type State =
  | { status: "loading" }
  | { status: "unauthenticated" }
  | { status: "forbidden"; message: string }
  | { status: "error"; message: string }
  | { status: "ready"; admin: PlatformAdminMe };

/**
 * Protects /admin/*: cookie session + platform-admin API check.
 * Does not use WorkspaceGate — workspace ownership is never enough.
 */
export function AdminGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const admin = await getPlatformAdminMe();
        await refreshPlatformCsrf();
        if (!cancelled) setState({ status: "ready", admin });
      } catch (err) {
        if (cancelled) return;
        if (isUnauthenticatedError(err)) {
          router.replace("/sign-in?next=/admin");
          setState({ status: "unauthenticated" });
          return;
        }
        if (err instanceof ApiError && err.status === 403) {
          setState({
            status: "forbidden",
            message: "Platform administration access is required.",
          });
          return;
        }
        setState({
          status: "error",
          message: formatApiErrorMessage(err, "Could not verify platform admin access."),
        });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function handleLogout() {
    try {
      await platformAdminLogout();
    } catch {
      clearClientSession();
    }
    router.replace("/sign-in");
  }

  if (state.status === "loading" || state.status === "unauthenticated") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-page px-4">
        <p role="status" className="text-muted">
          Checking platform access…
        </p>
      </div>
    );
  }

  if (state.status === "forbidden") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-page px-4">
        <div className="card max-w-md">
          <h1 className="text-xl font-bold text-navy">Access denied</h1>
          <p role="alert" className="mt-2 text-red-700">
            {state.message}
          </p>
          <p className="mt-2 text-sm text-muted">
            Workspace owners are not platform administrators. An operator must grant access with
            the grant_platform_admin CLI.
          </p>
          <div className="mt-6 flex gap-3">
            <Link href="/app" className="btn">
              Workspace
            </Link>
            <Link href="/" className="rounded-lg border border-line px-5 py-3 font-semibold">
              Home
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-page px-4">
        <div className="card max-w-md">
          <h1 className="text-xl font-bold text-navy">Admin check failed</h1>
          <p role="alert" className="mt-2 text-red-700">
            {state.message}
          </p>
          <Link href="/sign-in" className="btn mt-6 inline-block">
            Sign in
          </Link>
        </div>
      </div>
    );
  }

  return (
    <AdminShell adminEmail={state.admin.email} onLogout={handleLogout}>
      {children}
    </AdminShell>
  );
}
