import type { ReactNode } from "react";

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <p role="status" className="py-8 text-center text-muted">
      {label}
    </p>
  );
}

export function ErrorBlock({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="card border-red-200 bg-red-50">
      <p className="text-red-800">{message}</p>
      {onRetry && (
        <button type="button" className="btn mt-3 !py-2" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyBlock({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card py-10 text-center">
      <p className="font-semibold text-navy">{title}</p>
      {children && <div className="mt-2 text-muted">{children}</div>}
    </div>
  );
}
