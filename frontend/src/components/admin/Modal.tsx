"use client";

import { CircleAlert, X, type LucideIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { cx } from "@/lib/cx";
import { Button } from "./controls";

type ModalTone = "primary" | "danger" | "accent" | "success";

const HEADER_TONES: Record<ModalTone, string> = {
  primary: "bg-linear-to-r from-primary to-primary-hover",
  danger: "bg-linear-to-r from-red-600 to-red-700",
  accent: "bg-linear-to-r from-accent-hover to-accent",
  success: "bg-linear-to-r from-emerald-600 to-emerald-500",
};

const SIZES = {
  sm: "max-w-sm",
  md: "max-w-md",
  lg: "max-w-lg",
  xl: "max-w-2xl",
} as const;

function useBodyScrollLock(open: boolean) {
  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [open]);
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  icon: Icon,
  tone = "primary",
  footer,
  size = "md",
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  icon?: LucideIcon;
  tone?: ModalTone;
  footer?: ReactNode;
  size?: keyof typeof SIZES;
  children: ReactNode;
}) {
  const [mounted, setMounted] = useState(false);
  useBodyScrollLock(open);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!mounted || !open) return null;

  return createPortal(
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <button
        type="button"
        aria-label="Close dialog"
        onClick={onClose}
        className="absolute inset-0 animate-fade-in bg-black/60 backdrop-blur-md"
      />
      <div
        className={cx(
          "relative flex w-full animate-modal-in flex-col overflow-hidden rounded-2xl border border-gray-200/50 bg-white shadow-2xl",
          SIZES[size],
        )}
      >
        <header className={cx("flex items-start gap-3 px-6 py-5 text-white", HEADER_TONES[tone])}>
          {Icon && (
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white/15">
              <Icon className="h-5 w-5" aria-hidden />
            </span>
          )}
          <div className="min-w-0 flex-1">
            <h2 className="text-base font-bold tracking-tight">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs font-medium text-white/80">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-white/80 transition-colors hover:bg-white/15 hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden />
          </button>
        </header>
        <div className="custom-scrollbar max-h-[70vh] overflow-y-auto px-6 py-5">{children}</div>
        {footer && (
          <footer className="flex items-center justify-end gap-3 border-t border-gray-100 bg-gray-50/50 px-6 py-4">
            {footer}
          </footer>
        )}
      </div>
    </div>,
    document.body,
  );
}

/** Small destructive confirmation (design_guide.md: no coloured header, red confirm). */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  busy = false,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const [mounted, setMounted] = useState(false);
  useBodyScrollLock(open);
  useEffect(() => setMounted(true), []);
  if (!mounted || !open) return null;

  return createPortal(
    <div className="fixed inset-0 z-[10000] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <button
        type="button"
        aria-label="Close dialog"
        onClick={onClose}
        className="absolute inset-0 animate-fade-in bg-black/60 backdrop-blur-md"
      />
      <div className="relative w-full max-w-sm animate-modal-in rounded-2xl border border-gray-200/50 bg-white p-6 shadow-2xl">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-danger-soft text-danger">
            <CircleAlert className="h-5 w-5" aria-hidden />
          </span>
          <div>
            <h2 className="text-base font-bold tracking-tight text-gray-900">{title}</h2>
            <p className="mt-1 text-sm font-medium text-gray-500">{description}</p>
          </div>
        </div>
        <div className="mt-6 flex items-center justify-end gap-3">
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button variant="dangerSolid" onClick={onConfirm} busy={busy}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  );
}

/**
 * Reason-collecting action dialog used by workspace/user administrative actions.
 * The backend requires a reason that is written to the audit trail.
 */
export function ActionDialog({
  open,
  title,
  subtitle,
  description,
  warning,
  confirmLabel = "Confirm",
  requireReason = true,
  reasonMinLength = 3,
  tone = "primary",
  icon,
  busy = false,
  error,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  subtitle?: string;
  description?: string;
  warning?: string;
  confirmLabel?: string;
  requireReason?: boolean;
  reasonMinLength?: number;
  tone?: ModalTone;
  icon?: LucideIcon;
  busy?: boolean;
  error?: string | null;
  onConfirm: (reason: string) => void;
  onClose: () => void;
}) {
  const [reason, setReason] = useState("");
  const [touched, setTouched] = useState(false);

  useEffect(() => {
    if (open) {
      setReason("");
      setTouched(false);
    }
  }, [open]);

  const tooShort = requireReason && reason.trim().length < reasonMinLength;

  return (
    <Modal
      open={open}
      onClose={busy ? () => undefined : onClose}
      title={title}
      subtitle={subtitle}
      icon={icon}
      tone={tone}
      size="md"
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button
            variant={tone === "danger" ? "dangerSolid" : "primary"}
            busy={busy}
            onClick={() => {
              setTouched(true);
              if (tooShort) return;
              onConfirm(reason.trim());
            }}
          >
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {description && <p className="text-sm font-medium text-gray-600">{description}</p>}
        {warning && (
          <div className="rounded-xl border border-warning/30 bg-warning-soft px-4 py-3 text-sm font-semibold text-warning">
            {warning}
          </div>
        )}
        {requireReason && (
          <div>
            <label
              htmlFor="action-reason"
              className="mb-1.5 block text-[10px] font-bold uppercase tracking-widest text-gray-400"
            >
              Reason (required, audited)
            </label>
            <textarea
              id="action-reason"
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Describe why this administrative action is being taken"
              className={cx(
                "w-full rounded-xl border bg-white px-3.5 py-3 text-sm font-semibold text-gray-800 outline-none transition-all placeholder:font-medium placeholder:text-gray-400 focus:ring-4",
                touched && tooShort
                  ? "border-danger/50 focus:border-danger focus:ring-danger/10"
                  : "border-gray-200 focus:border-primary/45 focus:ring-primary/[0.06]",
              )}
            />
            {touched && tooShort && (
              <p className="mt-1.5 text-xs font-semibold text-danger">
                A reason of at least {reasonMinLength} characters is required.
              </p>
            )}
          </div>
        )}
        {error && (
          <p role="alert" className="rounded-xl border border-danger/20 bg-danger-soft px-4 py-3 text-sm font-semibold text-danger">
            {error}
          </p>
        )}
      </div>
    </Modal>
  );
}
