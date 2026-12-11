import Link from "next/link";
import { TrendingDown, TrendingUp, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "@/lib/cx";
import { Badge } from "./StatusBadge";

export type MetricTone = "primary" | "accent" | "success" | "info" | "warning" | "deep" | "danger";

const VARIANTS: Record<MetricTone, { well: string; line: string; glow: string }> = {
  primary: {
    well: "from-primary/15 to-primary/5 text-primary ring-primary/15",
    line: "from-primary to-primary/40",
    glow: "hover:shadow-primary/20",
  },
  accent: {
    well: "from-accent/30 to-accent/10 text-accent-hover ring-accent/30",
    line: "from-accent to-accent/40",
    glow: "hover:shadow-accent/25",
  },
  success: {
    well: "from-emerald-100 to-emerald-50 text-emerald-600 ring-emerald-200/60",
    line: "from-emerald-500 to-emerald-300",
    glow: "hover:shadow-emerald-500/20",
  },
  info: {
    well: "from-blue-100 to-blue-50 text-blue-600 ring-blue-200/60",
    line: "from-blue-500 to-blue-300",
    glow: "hover:shadow-blue-500/20",
  },
  warning: {
    well: "from-amber-100 to-amber-50 text-amber-600 ring-amber-200/60",
    line: "from-amber-500 to-amber-300",
    glow: "hover:shadow-amber-500/20",
  },
  deep: {
    well: "from-violet-100 to-violet-50 text-violet-600 ring-violet-200/60",
    line: "from-violet-500 to-violet-300",
    glow: "hover:shadow-violet-500/20",
  },
  danger: {
    well: "from-red-100 to-red-50 text-red-600 ring-red-200/60",
    line: "from-red-500 to-red-300",
    glow: "hover:shadow-red-500/20",
  },
};

export type Trend = { direction: "up" | "down" | "flat"; label: string };

function TrendPill({ trend }: { trend: Trend }) {
  const map = {
    up: "text-emerald-700 bg-emerald-50/80 ring-1 ring-emerald-200/40",
    down: "text-rose-700 bg-rose-50/80 ring-1 ring-rose-200/40",
    flat: "text-gray-600 bg-gray-100 ring-1 ring-gray-200",
  } as const;
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-full px-2 py-1 text-[10px] font-bold", map[trend.direction])}>
      {trend.direction === "up" && <TrendingUp className="h-3 w-3" aria-hidden />}
      {trend.direction === "down" && <TrendingDown className="h-3 w-3" aria-hidden />}
      {trend.label}
    </span>
  );
}

/**
 * Signature KPI card (design_guide.md §E "KPI cards"):
 * icon well + trend pill + mono metric + uppercase micro label, with hover lift
 * and a coloured bottom accent line.
 */
export function MetricCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "primary",
  trend,
  href,
  unavailable = false,
  delay = 0,
  className,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  icon: LucideIcon;
  tone?: MetricTone;
  trend?: Trend;
  href?: string;
  unavailable?: boolean;
  delay?: number;
  className?: string;
}) {
  const v = VARIANTS[tone];
  const inner = (
    <div
      className={cx(
        "group relative flex h-full flex-col overflow-hidden rounded-2xl border border-gray-200/60 bg-white/70 p-6 shadow-soft backdrop-blur-lg transition-all duration-300 hover:-translate-y-1 hover:shadow-xl",
        v.glow,
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <span className={cx("flex h-12 w-12 items-center justify-center rounded-xl bg-linear-to-br ring-1", v.well)}>
          <Icon className="h-6 w-6" strokeWidth={2.25} aria-hidden />
        </span>
        {trend ? <TrendPill trend={trend} /> : null}
        {unavailable ? <Badge tone="neutral">Unavailable</Badge> : null}
      </div>
      <p className="mt-4 font-mono text-3xl font-bold tracking-tight tabular-nums text-gray-900">{value}</p>
      <p className="mt-1 text-[10px] font-bold uppercase tracking-widest text-gray-400">{label}</p>
      {hint && <p className="mt-1.5 text-xs font-medium text-gray-400">{hint}</p>}
      <span
        aria-hidden
        className={cx(
          "absolute inset-x-0 bottom-0 h-[3px] bg-linear-to-r opacity-0 transition-opacity duration-300 group-hover:opacity-100",
          v.line,
        )}
      />
    </div>
  );

  return (
    <div className="animate-fade-in-up" style={{ animationDelay: `${delay}ms` }}>
      {href ? (
        <Link href={href} className="block h-full rounded-2xl">
          {inner}
        </Link>
      ) : (
        inner
      )}
    </div>
  );
}
