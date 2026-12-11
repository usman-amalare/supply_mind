import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/marketing/Nav";

export function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-page">
      <header className="border-b border-line bg-white">
        <div className="wrap flex h-16 items-center justify-between">
          <Logo href="/" />
          <Link href="/" className="text-sm text-muted hover:text-ink">
            Back to home
          </Link>
        </div>
      </header>
      <main className="wrap flex justify-center py-16">
        <div className="w-full max-w-md">
          <h1 className="text-3xl font-bold tracking-tight text-navy">{title}</h1>
          <p className="mt-2 text-muted">{subtitle}</p>
          <div className="card mt-8">{children}</div>
        </div>
      </main>
    </div>
  );
}
