import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

/**
 * Frosted section panel (design_guide.md §E "Premium frosted card").
 * Optional 3px gradient top bar, header strip and muted description.
 */
export function SectionCard({
  title,
  description,
  eyebrow,
  icon: Icon,
  actions,
  accent = false,
  className,
  bodyClassName,
  children,
}: {
  title?: string;
  description?: string;
  eyebrow?: string;
  icon?: LucideIcon;
  actions?: ReactNode;
  accent?: boolean;
  className?: string;
  bodyClassName?: string;
  children: ReactNode;
}) {
  const hasHeader = Boolean(title || eyebrow || actions);
  return (
    <section
      className={cx(
        "relative overflow-hidden rounded-2xl border border-gray-200/60 bg-white/70 shadow-soft backdrop-blur-lg",
        className,
      )}
    >
      {accent && (
        <span
          aria-hidden
          className="absolute inset-x-0 top-0 h-[3px] bg-linear-to-r from-primary via-primary/70 to-accent"
        />
      )}
      {hasHeader && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-100/80 px-5 py-4">
          <div className="flex min-w-0 items-center gap-3">
            {Icon && (
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <Icon className="h-5 w-5" aria-hidden />
              </span>
            )}
            <div className="min-w-0">
              {eyebrow && (
                <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-gray-400">{eyebrow}</p>
              )}
              {title && (
                <h2 className="truncate text-lg font-bold tracking-tight text-gray-900">{title}</h2>
              )}
            </div>
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
      )}
      {description && (
        <p className="px-5 pt-4 text-sm font-medium text-gray-500">{description}</p>
      )}
      <div className={cx("p-5", bodyClassName)}>{children}</div>
    </section>
  );
}

/** Lightweight section heading used outside of a card surface. */
export function SectionHeader({
  title,
  description,
  actions,
  className,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cx("flex flex-wrap items-end justify-between gap-3", className)}>
      <div>
        <h2 className="text-lg font-bold tracking-tight text-gray-900">{title}</h2>
        {description && <p className="mt-0.5 text-sm font-medium text-gray-500">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}
