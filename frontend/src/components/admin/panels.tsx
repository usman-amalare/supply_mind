import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "@/lib/cx";
import { Badge, StatusDot, type Tone } from "./StatusBadge";

const WELL_BG: Record<Tone, string> = {
  primary: "bg-primary/10 text-primary",
  success: "bg-success-soft text-success-strong",
  danger: "bg-danger-soft text-danger",
  info: "bg-info-soft text-info",
  warning: "bg-warning-soft text-warning",
  accent: "bg-accent-light text-accent-hover",
  neutral: "bg-gray-100 text-gray-500",
};

export type ActivityItem = {
  id: string;
  title: string;
  meta?: string;
  time?: string;
  tone?: Tone;
  icon: LucideIcon;
};

export function ActivityFeed({
  items,
  empty,
}: {
  items: ActivityItem[];
  empty?: ReactNode;
}) {
  if (items.length === 0) {
    return <>{empty ?? <p className="text-sm font-medium text-gray-400">No recent activity.</p>}</>;
  }
  return (
    <ol className="space-y-1">
      {items.map((item, i) => {
        const Icon = item.icon;
        const tone = item.tone ?? "primary";
        return (
          <li
            key={item.id}
            className="flex animate-fade-in-up items-start gap-3 rounded-xl px-2 py-2.5 transition-colors hover:bg-primary/[0.02]"
            style={{ animationDelay: `${i * 40}ms` }}
          >
            <span className={cx("mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg", WELL_BG[tone])}>
              <Icon className="h-4 w-4" aria-hidden />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-gray-800">{item.title}</p>
              {item.meta && <p className="truncate text-xs font-medium text-gray-400">{item.meta}</p>}
            </div>
            {item.time && (
              <span className="shrink-0 whitespace-nowrap font-mono text-[11px] font-semibold text-gray-400">
                {item.time}
              </span>
            )}
          </li>
        );
      })}
    </ol>
  );
}

export function HealthIndicator({
  label,
  status,
  tone,
  detail,
  icon: Icon,
}: {
  label: string;
  status: string;
  tone: Tone;
  detail?: string;
  icon: LucideIcon;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5 transition-shadow hover:shadow-soft">
      <div className="flex min-w-0 items-center gap-3">
        <span className={cx("flex h-9 w-9 shrink-0 items-center justify-center rounded-xl", WELL_BG[tone])}>
          <Icon className="h-4 w-4" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-bold text-gray-800">{label}</p>
          {detail && <p className="truncate text-xs font-medium text-gray-400">{detail}</p>}
        </div>
      </div>
      <Badge tone={tone}>
        <StatusDot tone={tone} pulse={tone === "success"} />
        {status}
      </Badge>
    </div>
  );
}
