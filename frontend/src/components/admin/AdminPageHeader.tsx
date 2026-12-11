import { Sparkles, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/**
 * Admin page header (design_guide.md §E "Page headers"):
 * primary gradient icon tile + eyebrow + H1 + subtitle + contextual actions.
 */
export function AdminPageHeader({
  icon: Icon,
  eyebrow,
  title,
  subtitle,
  actions,
  sparkle = false,
}: {
  icon: LucideIcon;
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  sparkle?: boolean;
}) {
  return (
    <header className="flex animate-fade-in-up flex-wrap items-start justify-between gap-4">
      <div className="flex items-start gap-4">
        <span className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-linear-to-br from-primary to-primary-hover text-white shadow-xl shadow-primary/25 ring-2 ring-primary/15">
          <Icon className="h-6 w-6" strokeWidth={2.25} aria-hidden />
          {sparkle && (
            <span className="absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-accent text-white ring-2 ring-white">
              <Sparkles className="h-3 w-3" aria-hidden />
            </span>
          )}
        </span>
        <div className="min-w-0">
          {eyebrow && (
            <p className="text-[11px] font-bold uppercase tracking-[0.22em] text-primary/80">{eyebrow}</p>
          )}
          <h1 className="text-3xl font-extrabold tracking-tight text-gray-900 lg:text-[2.35rem]">
            {title}
          </h1>
          {subtitle && <p className="mt-1 max-w-3xl text-sm font-medium text-gray-500">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
