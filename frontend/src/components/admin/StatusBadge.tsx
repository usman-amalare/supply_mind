import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

export type Tone = "primary" | "success" | "danger" | "info" | "warning" | "accent" | "neutral";

const TONE_CLASSES: Record<Tone, string> = {
  primary: "bg-primary/10 text-primary ring-1 ring-primary/20",
  success: "bg-success-soft text-success-strong ring-1 ring-success/25",
  danger: "bg-danger-soft text-danger ring-1 ring-danger/20",
  info: "bg-info-soft text-info ring-1 ring-info/20",
  warning: "bg-warning-soft text-warning ring-1 ring-warning/25",
  accent: "bg-accent-light text-accent-hover ring-1 ring-accent/30",
  neutral: "bg-gray-100 text-gray-600 ring-1 ring-gray-200",
};

const DOT_CLASSES: Record<Tone, string> = {
  primary: "bg-primary",
  success: "bg-emerald-500",
  danger: "bg-red-500",
  info: "bg-blue-500",
  warning: "bg-amber-500",
  accent: "bg-accent",
  neutral: "bg-gray-400",
};

export function Badge({
  tone = "neutral",
  children,
  className,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold",
        TONE_CLASSES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StatusDot({ tone = "success", pulse = false }: { tone?: Tone; pulse?: boolean }) {
  return (
    <span className="relative flex h-2 w-2">
      {pulse && (
        <span
          className={cx("absolute inline-flex h-full w-full animate-ping rounded-full opacity-60", DOT_CLASSES[tone])}
          aria-hidden
        />
      )}
      <span className={cx("relative inline-flex h-2 w-2 rounded-full", DOT_CLASSES[tone])} aria-hidden />
    </span>
  );
}

export function LiveBadge({ label = "Live", tone = "success" }: { label?: string; tone?: Tone }) {
  return (
    <Badge tone={tone}>
      <StatusDot tone={tone} pulse />
      {label}
    </Badge>
  );
}

/** Semantic tones for the platform-admin status vocabulary. */
export function workspaceTone(suspended: boolean): Tone {
  return suspended ? "warning" : "success";
}

export function workerTone(status: "ok" | "stale" | "unavailable"): Tone {
  if (status === "ok") return "success";
  if (status === "stale") return "warning";
  return "neutral";
}

export function boolTone(value: boolean): Tone {
  return value ? "success" : "neutral";
}
