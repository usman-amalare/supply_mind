"use client";

import { ChevronDown, Loader2, Search, X } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cx } from "@/lib/cx";

export function SearchInput({
  value,
  onChange,
  placeholder = "Search",
  onSearch,
  ariaLabel,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  onSearch?: () => void;
  ariaLabel?: string;
  className?: string;
}) {
  return (
    <div className={cx("group relative", className)}>
      <Search
        className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400 transition-colors group-focus-within:text-primary"
        aria-hidden
      />
      <input
        type="search"
        aria-label={ariaLabel ?? placeholder}
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && onSearch) onSearch();
        }}
        className="w-full rounded-xl border border-gray-200/70 bg-white/70 py-3.5 pl-12 pr-10 text-sm font-semibold text-gray-800 shadow-panel outline-none backdrop-blur transition-all placeholder:font-medium placeholder:text-gray-400 focus:border-primary/45 focus:ring-4 focus:ring-primary/[0.06]"
      />
      {value && (
        <button
          type="button"
          onClick={() => onChange("")}
          aria-label="Clear search"
          className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600"
        >
          <X className="h-3.5 w-3.5" aria-hidden />
        </button>
      )}
    </div>
  );
}

export function FilterSelect<T extends string>({
  value,
  onChange,
  options,
  ariaLabel,
  className,
}: {
  value: T;
  onChange: (value: T) => void;
  options: { value: T; label: string }[];
  ariaLabel: string;
  className?: string;
}) {
  return (
    <div className={cx("relative", className)}>
      <select
        aria-label={ariaLabel}
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        className="w-full appearance-none rounded-xl border border-gray-200/70 bg-white/70 py-3.5 pl-4 pr-10 text-sm font-semibold text-gray-700 shadow-panel outline-none backdrop-blur transition-all focus:border-primary/45 focus:ring-4 focus:ring-primary/[0.06]"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400"
        aria-hidden
      />
    </div>
  );
}

type ButtonVariant = "primary" | "ghost" | "danger" | "dangerSolid" | "subtle";

const BTN_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "bg-linear-to-r from-primary via-primary/95 to-primary/85 text-white shadow-lg shadow-primary/20 hover:shadow-xl hover:brightness-110",
  ghost:
    "border border-gray-200 bg-white text-gray-700 shadow-panel hover:border-primary/45 hover:bg-primary/5 hover:text-primary",
  danger: "border border-red-200 bg-white text-danger hover:bg-danger hover:text-white",
  dangerSolid: "bg-danger text-white shadow-lg shadow-danger/20 hover:bg-red-700",
  subtle: "bg-gray-100 text-gray-600 hover:bg-gray-200",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: "sm" | "md";
  busy?: boolean;
  icon?: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  busy = false,
  icon,
  children,
  className,
  disabled,
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      disabled={disabled || busy}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-xl font-bold transition-all active:scale-95 disabled:cursor-not-allowed disabled:opacity-60",
        size === "sm" ? "px-3.5 py-2 text-xs" : "px-5 py-2.5 text-sm",
        BTN_VARIANTS[variant],
        className,
      )}
    >
      {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}
