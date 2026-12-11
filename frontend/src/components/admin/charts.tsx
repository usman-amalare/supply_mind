import { cx } from "@/lib/cx";
import type { Tone } from "./StatusBadge";

const BAR_TONES: Record<Tone, string> = {
  primary: "bg-linear-to-r from-primary to-primary/60",
  accent: "bg-linear-to-r from-accent to-accent/60",
  success: "bg-linear-to-r from-emerald-500 to-emerald-400",
  danger: "bg-linear-to-r from-red-500 to-red-400",
  info: "bg-linear-to-r from-blue-500 to-blue-400",
  warning: "bg-linear-to-r from-amber-500 to-amber-400",
  neutral: "bg-linear-to-r from-gray-400 to-gray-300",
};

export function BarList({
  items,
  className,
}: {
  items: { label: string; value: number; tone?: Tone; hint?: string }[];
  className?: string;
}) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return (
    <ul className={cx("space-y-4", className)}>
      {items.map((item) => (
        <li key={item.label}>
          <div className="mb-1.5 flex items-baseline justify-between gap-3">
            <span className="truncate text-sm font-semibold text-gray-700">{item.label}</span>
            <span className="shrink-0 font-mono text-sm font-bold tabular-nums text-gray-900">
              {item.value.toLocaleString()}
              {item.hint && <span className="ml-1.5 text-[11px] font-medium text-gray-400">{item.hint}</span>}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-gray-100">
            <div
              className={cx("h-full rounded-full transition-all duration-500", BAR_TONES[item.tone ?? "primary"])}
              style={{ width: `${Math.max(2, (item.value / max) * 100)}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

export type DonutSegment = { label: string; value: number; color: string };

export function Donut({
  segments,
  size = 168,
  thickness = 18,
  centerValue,
  centerLabel,
}: {
  segments: DonutSegment[];
  size?: number;
  thickness?: number;
  centerValue?: string;
  centerLabel?: string;
}) {
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  const safeTotal = total > 0 ? total : 1;
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-wrap items-center justify-center gap-6">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        className="-rotate-90 shrink-0"
        role="img"
        aria-label={centerLabel ?? "Distribution"}
      >
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="#eef0f3" strokeWidth={thickness} />
        {segments.map((segment) => {
          const length = (segment.value / safeTotal) * circumference;
          const circle = (
            <circle
              key={segment.label}
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke={segment.color}
              strokeWidth={thickness}
              strokeDasharray={`${length} ${circumference - length}`}
              strokeDashoffset={-offset}
            />
          );
          offset += length;
          return circle;
        })}
      </svg>
      <div className="space-y-2">
        {centerValue !== undefined && (
          <div className="mb-2">
            <p className="font-mono text-2xl font-bold tracking-tight text-gray-900">{centerValue}</p>
            {centerLabel && (
              <p className="text-[10px] font-bold uppercase tracking-widest text-gray-400">{centerLabel}</p>
            )}
          </div>
        )}
        {segments.map((segment) => (
          <div key={segment.label} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: segment.color }} aria-hidden />
            <span className="text-sm font-semibold text-gray-600">{segment.label}</span>
            <span className="ml-1 font-mono text-sm font-bold tabular-nums text-gray-900">{segment.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
