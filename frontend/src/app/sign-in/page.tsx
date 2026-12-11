"use client";

import Link from "next/link";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AuthShell } from "@/components/auth/AuthShell";
import { PasswordField } from "@/components/auth/PasswordField";
import { formatApiErrorMessage, getCurrentUser, login } from "@/lib/api";

export default function SignInPage() {
  return (
    <Suspense
      fallback={
        <AuthShell title="Sign in" subtitle="Loading…">
          <p role="status" className="text-muted">
            Please wait…
          </p>
        </AuthShell>
      }
    >
      <SignInForm />
    </Suspense>
  );
}

function SignInForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await getCurrentUser();
        if (!cancelled) {
          router.replace("/app");
        }
      } catch {
        if (!cancelled) setChecking(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login({ email: email.trim(), password });
      router.replace("/app");
    } catch (err) {
      setError(formatApiErrorMessage(err, "Sign in failed. Check that the API is reachable."));
    } finally {
      setLoading(false);
    }
  }

  const localLogout = searchParams.get("logout") === "local";

  if (checking) {
    return (
      <AuthShell title="Sign in" subtitle="Checking for an existing session…">
        <p role="status" className="text-muted">
          Please wait…
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Sign in" subtitle="Use your SupplyMind account email and password.">
      {localLogout && (
        <p role="status" className="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Local sign-out completed. The server may not have confirmed session revocation — sign in
          again if you still appear authenticated.
        </p>
      )}
      <form className="space-y-4" onSubmit={onSubmit} noValidate>
        <label className="block text-sm font-semibold">
          Email
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-lg border border-line px-3 py-2 font-normal"
          />
        </label>
        <PasswordField
          label="Password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}
        <button type="submit" className="btn w-full text-center" disabled={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <p className="mt-4 text-sm text-muted">
        No account yet?{" "}
        <Link href="/sign-up" className="font-semibold text-blue">
          Create one
        </Link>
      </p>
    </AuthShell>
  );
}
