"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { AuthShell } from "@/components/auth/AuthShell";
import { PasswordField } from "@/components/auth/PasswordField";
import {
  ApiError,
  formatApiErrorMessage,
  getCurrentUser,
  register,
} from "@/lib/api";

const PASSWORD_HINT =
  "Password must be 10–128 characters (backend validation).";

export default function SignUpPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await getCurrentUser();
        if (!cancelled) router.replace("/app");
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

    if (password.length < 10 || password.length > 128) {
      setError(PASSWORD_HINT);
      return;
    }
    if (!workspaceName.trim()) {
      setError("Workspace name is required.");
      return;
    }

    setLoading(true);
    try {
      await register({
        email: email.trim(),
        password,
        workspace_name: workspaceName.trim(),
      });
      // Onboarding wizard is a later stage; enter the protected workspace with the new session.
      router.replace("/app");
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setError(err.message || "An account with this email already exists.");
      } else {
        setError(
          formatApiErrorMessage(err, "Sign up failed. Check that the API is reachable."),
        );
      }
    } finally {
      setLoading(false);
    }
  }

  if (checking) {
    return (
      <AuthShell title="Create your account" subtitle="Checking for an existing session…">
        <p role="status" className="text-muted">
          Please wait…
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="Registers an owner account and workspace. Default timezone Africa/Lagos and currency NGN are set by the backend."
    >
      <form className="space-y-4" onSubmit={onSubmit} noValidate>
        <label className="block text-sm font-semibold">
          Workspace name
          <input
            type="text"
            autoComplete="organization"
            required
            maxLength={200}
            value={workspaceName}
            onChange={(e) => setWorkspaceName(e.target.value)}
            className="mt-1 w-full rounded-lg border border-line px-3 py-2 font-normal"
          />
        </label>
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
          autoComplete="new-password"
          required
          minLength={10}
          maxLength={128}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <p className="text-xs text-muted">{PASSWORD_HINT}</p>
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}
        <button type="submit" className="btn w-full text-center" disabled={loading}>
          {loading ? "Creating account…" : "Create account"}
        </button>
      </form>
      <p className="mt-4 text-sm text-muted">
        Already registered?{" "}
        <Link href="/sign-in" className="font-semibold text-blue">
          Sign in
        </Link>
      </p>
    </AuthShell>
  );
}
