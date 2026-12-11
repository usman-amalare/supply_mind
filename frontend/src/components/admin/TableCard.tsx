import { ChevronLeft, ChevronRight, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

/** Frosted table container with a header strip and primary count pill. */
export function TableCard({
  title,
  count,
  icon: Icon,
  actions,
  children,
  footer,
  className,
}: {
  title?: string;
  count?: number;
  icon?: LucideIcon;
  actions?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cx(
        "relative overflow-hidden rounded-2xl border border-gray-200/60 bg-white/70 shadow-soft backdrop-blur-lg",
        className,
      )}
    >
      {(title || actions) && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-100/80 bg-linear-to-r from-gray-50/50 via-white to-transparent px-5 py-4">
          <div className="flex min-w-0 items-center gap-3">
            {Icon && (
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <Icon className="h-5 w-5" aria-hidden />
              </span>
            )}
            <div className="flex min-w-0 items-center gap-2">
              {title && <h2 className="truncate text-base font-bold tracking-tight text-gray-900">{title}</h2>}
              {typeof count === "number" && (
                <span className="rounded-full bg-primary/10 px-2 py-0.5 font-mono text-xs font-bold text-primary">
                  {count}
                </span>
              )}
            </div>
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
      )}
      {children}
      {footer && <div className="border-t border-gray-100/80 px-5 py-4">{footer}</div>}
    </section>
  );
}

export function Table({
  children,
  minWidth = "min-w-[52rem]",
  className,
}: {
  children: ReactNode;
  minWidth?: string;
  className?: string;
}) {
  return (
    <div className="custom-scrollbar overflow-x-auto">
      <table className={cx("w-full border-collapse text-left text-sm", minWidth, className)}>{children}</table>
    </div>
  );
}

export function THead({ children }: { children: ReactNode }) {
  return <thead className="bg-linear-to-r from-gray-50/70 via-white to-transparent">{children}</thead>;
}

export function TH({
  children,
  align = "left",
  className,
}: {
  children?: ReactNode;
  align?: "left" | "right" | "center";
  className?: string;
}) {
  return (
    <th
      scope="col"
      className={cx(
        "border-b border-gray-100 px-5 py-3.5 text-[10px] font-bold uppercase tracking-widest text-gray-400",
        align === "right" && "text-right",
        align === "center" && "text-center",
        className,
      )}
    >
      {children}
    </th>
  );
}

export function TR({
  children,
  className,
  onClick,
}: {
  children: ReactNode;
  className?: string;
  onClick?: () => void;
}) {
  return (
    <tr
      onClick={onClick}
      className={cx(
        "border-b border-gray-100/70 transition-colors last:border-0",
        onClick && "cursor-pointer hover:bg-primary/[0.03]",
        !onClick && "hover:bg-primary/[0.015]",
        className,
      )}
    >
      {children}
    </tr>
  );
}

export function TD({
  children,
  align = "left",
  mono = false,
  className,
}: {
  children?: ReactNode;
  align?: "left" | "right" | "center";
  mono?: boolean;
  className?: string;
}) {
  return (
    <td
      className={cx(
        "px-5 py-4 align-middle text-gray-600",
        align === "right" && "text-right",
        align === "center" && "text-center",
        mono && "font-mono tabular-nums",
        className,
      )}
    >
      {children}
    </td>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onPage,
  busy = false,
  unit = "results",
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
  busy?: boolean;
  unit?: string;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);

  const btn =
    "inline-flex h-9 w-9 items-center justify-center rounded-xl border border-gray-200 bg-white text-gray-600 shadow-panel transition-all hover:border-primary/45 hover:bg-primary/5 hover:text-primary active:scale-95 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-gray-200 disabled:hover:bg-white disabled:hover:text-gray-600";

  return (
    <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
      <p className="text-xs font-semibold text-gray-500">
        Showing <span className="font-mono text-gray-700">{from}</span>–
        <span className="font-mono text-gray-700">{to}</span> of{" "}
        <span className="font-mono text-gray-700">{total}</span> {unit}
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className={btn}
          aria-label="Previous page"
          disabled={busy || page <= 1}
          onClick={() => onPage(page - 1)}
        >
          <ChevronLeft className="h-4 w-4" aria-hidden />
        </button>
        <span className="text-xs font-semibold text-gray-500">
          Page <span className="font-mono text-gray-700">{page}</span> /{" "}
          <span className="font-mono text-gray-700">{pages}</span>
        </span>
        <button
          type="button"
          className={btn}
          aria-label="Next page"
          disabled={busy || page >= pages}
          onClick={() => onPage(page + 1)}
        >
          <ChevronRight className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}
