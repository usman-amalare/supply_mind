"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { Shell } from "@/components/dash/Shell";
import {
  bootstrapSession,
  endSession,
  getOnboardingStatus,
  type SessionSnapshot,
  type UserView,
  type WorkspaceView,
} from "@/lib/api";

type ReadySession = { user: UserView; workspace: WorkspaceView };

/**
 * Protects /app/* using browser→API cookie sessions.
 * Next.js middleware cannot validate the API-origin HttpOnly cookie.
 */
export function WorkspaceGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname() ?? "";
  const [snapshot, setSnapshot] = useState<SessionSnapshot>({ status: "loading" });
  const [logoutNote, setLogoutNote] = useState<string | null>(null);
  const [onboardingReady, setOnboardingReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const next = await bootstrapSession();
      if (cancelled) return;
      if (next.status === "unauthenticated") {
        router.replace("/sign-in");
        return;
      }
      if (!cancelled) {
        setSnapshot(next);
        setOnboardingReady(true);
      }
      if (cancelled || next.status !== "ready") return;
      try {
        const onboarding = await getOnboardingStatus();
        const complete = Boolean(onboarding.completed_at) || onboarding.step === "finish";
        if (!complete && !pathname.startsWith("/app/onboarding")) {
          router.replace("/app/onboarding");
        } else if (complete && pathname.startsWith("/app/onboarding")) {
          router.replace("/app");
        }
      } catch {
        // If onboarding status fails, still allow workspace entry.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [router, pathname]);

  async function handleLogout() {
    const result = await endSession();
    if (!result.revoked) {
      setLogoutNote(
        result.errorMessage ??
          "Could not confirm server sign-out. Local session state was cleared.",
      );
    }
    router.replace(result.revoked ? "/sign-in" : "/sign-in?logout=local");
  }

  if (snapshot.status === "loading" || (snapshot.status === "ready" && !onboardingReady)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-page px-4">
        <p role="status" className="text-muted">
          Checking your session…
        </p>
      </div>
    );
  }

  if (snapshot.status === "unauthenticated") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-page px-4">
        <div className="card max-w-md text-center">
          <p role="status" className="text-muted">
            Redirecting to sign in…
          </p>
          <Link href="/sign-in" className="btn mt-4 inline-block">
            Sign in
          </Link>
        </div>
      </div>
    );
  }

  if (snapshot.status === "error") {
    return (
      <Unavailable
        title="Session check failed"
        message={snapshot.message}
        actions={
          <>
            <Link href="/sign-in" className="btn">
              Sign in
            </Link>
            <Link href="/" className="rounded-lg border border-line bg-white px-5 py-3 font-semibold">
              Home
            </Link>
          </>
        }
      />
    );
  }

  if (snapshot.status === "workspace_unavailable") {
    return (
      <Unavailable
        title="Workspace unavailable"
        message={snapshot.message}
        detail={`Signed in as ${snapshot.user.email}, but no usable workspace membership was found.`}
        actions={
          <button type="button" className="btn" onClick={() => void handleLogout()}>
            Sign out
          </button>
        }
      />
    );
  }

  const ready: ReadySession = { user: snapshot.user, workspace: snapshot.workspace };

  return (
    <Shell
      userEmail={ready.user.email}
      workspaceName={ready.workspace.name}
      onLogout={handleLogout}
      logoutNote={logoutNote}
    >
      {children}
    </Shell>
  );
}

function Unavailable({
  title,
  message,
  detail,
  actions,
}: {
  title: string;
  message: string;
  detail?: string;
  actions: ReactNode;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-page px-4">
      <div className="card max-w-md">
        <h1 className="text-xl font-bold text-navy">{title}</h1>
        <p role="alert" className="mt-2 text-red-700">
          {message}
        </p>
        {detail && <p className="mt-2 text-sm text-muted">{detail}</p>}
        <div className="mt-6 flex flex-wrap gap-3">{actions}</div>
      </div>
    </div>
  );
}
