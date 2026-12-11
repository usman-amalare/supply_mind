import { CircleAlert, Info, Loader2, RefreshCw, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" className="flex flex-col items-center justify-center gap-3 py-16">
      <Loader2 className="h-6 w-6 animate-spin text-primary" aria-hidden />
      <p className="text-sm font-bold text-gray-700">{label}</p>
      <p className="text-xs font-medium text-gray-400">Fetching live platform data…</p>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div className={cx("relative overflow-hidden rounded-xl bg-gray-100", className)}>
      <span
        aria-hidden
        className="absolute inset-0 animate-shimmer bg-linear-to-r from-transparent via-white/70 to-transparent"
      />
    </div>
  );
}

export function TableSkeleton({ rows = 6, columns = 4 }: { rows?: number; columns?: number }) {
  return (
    <div className="divide-y divide-gray-100" aria-hidden>
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="flex items-center gap-4 px-5 py-4">
          {Array.from({ length: columns }).map((__, c) => (
            <Skeleton key={c} className={cx("h-4", c === 0 ? "w-40" : "flex-1")} />
          ))}
        </div>
      ))}
    </div>
  );
}

export function CardGridSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4" aria-hidden>
      {Array.from({ length: count }).map((_, i) => (
        <Skeleton key={i} className="h-36 rounded-2xl" />
      ))}
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-full bg-gray-100 text-gray-400">
        <Icon className="h-6 w-6" aria-hidden />
      </span>
      <p className="text-base font-bold text-gray-800">{title}</p>
      {description && <p className="max-w-sm text-sm font-medium text-gray-400">{description}</p>}
      {action && <div className="mt-1">{action}</div>}
    </div>
  );
}

export function RetryButton({
  onClick,
  busy = false,
  label = "Try again",
  tone = "danger",
}: {
  onClick: () => void;
  busy?: boolean;
  label?: string;
  tone?: "danger" | "primary";
}) {
  const tones = {
    danger:
      "border-danger/30 text-danger hover:bg-danger hover:text-white focus-visible:outline-none",
    primary:
      "border-primary/30 text-primary hover:bg-primary hover:text-white focus-visible:outline-none",
  } as const;
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      className={cx(
        "inline-flex items-center gap-2 rounded-xl border bg-white px-4 py-2 text-xs font-bold transition-all active:scale-95 disabled:cursor-not-allowed disabled:opacity-50",
        tones[tone],
      )}
    >
      {busy ? (
        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
      ) : (
        <RefreshCw className="h-3.5 w-3.5" aria-hidden />
      )}
      {label}
    </button>
  );
}

export function InlineError({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-danger/20 bg-danger-soft px-5 py-4"
    >
      <div className="flex items-start gap-3">
        <CircleAlert className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden />
        <p className="text-sm font-semibold text-danger">{message}</p>
      </div>
      {onRetry && <RetryButton onClick={onRetry} />}
    </div>
  );
}

/** Honest "not available" panel for data the backend does not expose. */
export function UnavailableNotice({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-gray-200 bg-gray-50/70 px-4 py-3">
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-gray-400" aria-hidden />
      <div>
        <p className="text-[10px] font-bold uppercase tracking-widest text-gray-500">{title}</p>
        {children && <p className="mt-1 text-sm font-medium text-gray-500">{children}</p>}
      </div>
    </div>
  );
}
