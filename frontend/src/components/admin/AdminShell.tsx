"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import {
  Activity,
  Building2,
  ClipboardList,
  Cpu,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Shield,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { cx } from "@/lib/cx";

type NavItem = { href: string; label: string; icon: LucideIcon; exact?: boolean };
type NavGroup = { label: string; items: NavItem[] };

const NAV: NavGroup[] = [
  {
    label: "Overview",
    items: [{ href: "/admin", label: "Overview", icon: LayoutDashboard, exact: true }],
  },
  {
    label: "Platform",
    items: [
      { href: "/admin/workspaces", label: "Workspaces", icon: Building2 },
      { href: "/admin/users", label: "Users", icon: Users },
    ],
  },
  {
    label: "Monitoring",
    items: [
      { href: "/admin/usage", label: "AI Usage", icon: Cpu },
      { href: "/admin/jobs", label: "Background Jobs", icon: Activity },
      { href: "/admin/health", label: "System Health", icon: HeartPulse },
    ],
  },
  {
    label: "Security",
    items: [{ href: "/admin/audit-logs", label: "Audit Logs", icon: ClipboardList }],
  },
  {
    label: "Configuration",
    items: [{ href: "/admin/settings", label: "Settings", icon: Settings }],
  },
];

const ALL_ITEMS = NAV.flatMap((g) => g.items.map((i) => ({ ...i, group: g.label })));

function isActive(pathname: string, item: NavItem): boolean {
  return item.exact ? pathname === item.href : pathname === item.href || pathname.startsWith(`${item.href}/`);
}

function initials(email: string): string {
  const local = email.split("@")[0] ?? email;
  const parts = local.split(/[._-]+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return local.slice(0, 2).toUpperCase();
}

/** Dual-tone brand lockup (design_guide.md §A "Dual brand lockup"). */
function BrandLockup({ collapsed }: { collapsed: boolean }) {
  return (
    <Link
      href="/admin"
      className="group flex items-center gap-2.5 overflow-hidden rounded-xl px-1 py-1"
      aria-label="SupplyMind platform administration"
    >
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-linear-to-br from-primary to-primary-hover text-white shadow-lg shadow-primary/25">
        <Shield className="h-[18px] w-[18px]" strokeWidth={2.4} aria-hidden />
      </span>
      <span className={cx("min-w-0 transition-opacity duration-200", collapsed && "lg:opacity-0")}>
        <span className="block text-[15px] font-extrabold leading-none tracking-tight">
          <span className="text-primary">Supply</span>
          <span className="text-accent-hover">Mind</span>
        </span>
        <span className="mt-0.5 block truncate text-[10px] font-bold uppercase tracking-[0.18em] text-gray-400">
          Platform admin
        </span>
      </span>
    </Link>
  );
}

export function AdminShell({
  adminEmail,
  onLogout,
  children,
}: {
  adminEmail: string;
  onLogout: () => void | Promise<void>;
  children: ReactNode;
}) {
  const pathname = usePathname() ?? "/admin";
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  const current = ALL_ITEMS.find((i) => isActive(pathname, i));

  // Close the mobile drawer whenever the route changes.
  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  async function handleLogout() {
    setSigningOut(true);
    try {
      await onLogout();
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div className="admin-scope relative min-h-screen bg-canvas">
      {/* Ambient mesh + brand orbs (design_guide.md §J.9) */}
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
        <div className="absolute inset-0 bg-linear-to-b from-gray-50/90 via-white to-[#f4f6fb]" />
        <div className="absolute -left-40 -top-40 h-[26rem] w-[26rem] rounded-full bg-primary/[0.07] blur-3xl" />
        <div className="absolute -right-32 top-1/3 h-80 w-80 rounded-full bg-accent/20 blur-3xl" />
        <div className="absolute bottom-0 left-1/4 h-72 w-72 rounded-full bg-emerald-400/[0.06] blur-3xl" />
      </div>

      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 animate-fade-in bg-black/40 backdrop-blur-sm lg:hidden"
        />
      )}

      <aside
        id="admin-sidebar"
        aria-label="Platform administration"
        className={cx(
          "fixed inset-y-0 left-0 z-50 flex w-[280px] flex-col border-r border-gray-200/70 bg-white/85 shadow-[4px_0_24px_rgba(0,0,0,0.02),1px_0_0_0_rgba(0,0,0,0.04)] backdrop-blur-md transition-all duration-300 ease-out lg:translate-x-0",
          collapsed ? "lg:w-[72px]" : "lg:w-60",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex items-center justify-between gap-2 px-4 py-4">
          <BrandLockup collapsed={collapsed} />
          <button
            type="button"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600 lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden />
          </button>
        </div>

        <nav className="custom-scrollbar flex-1 space-y-5 overflow-y-auto px-3 pb-4" aria-label="Admin sections">
          {NAV.map((group) => (
            <div key={group.label}>
              <p
                className={cx(
                  "px-3 pb-1.5 text-[10px] font-bold uppercase tracking-[0.15em] text-gray-400 transition-opacity duration-200",
                  collapsed && "lg:sr-only",
                )}
              >
                {group.label}
              </p>
              <ul className="space-y-1">
                {group.items.map((item) => {
                  const active = isActive(pathname, item);
                  const Icon = item.icon;
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        title={collapsed ? item.label : undefined}
                        aria-current={active ? "page" : undefined}
                        className={cx(
                          "group flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition-all duration-200",
                          active
                            ? "bg-primary font-bold text-white shadow-lg shadow-primary/20"
                            : "text-gray-600 hover:translate-x-0.5 hover:bg-primary/5 hover:text-primary",
                          collapsed && "lg:justify-center lg:px-0",
                        )}
                      >
                        <Icon
                          className={cx(
                            "h-5 w-5 shrink-0 transition-transform",
                            active
                              ? "text-white drop-shadow-[0_1px_3px_rgba(0,5,138,0.55)]"
                              : "text-gray-400 group-hover:text-primary",
                          )}
                          strokeWidth={2.15}
                          aria-hidden
                        />
                        <span className={cx("truncate", collapsed && "lg:sr-only")}>{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        <div className="border-t border-gray-100/80 p-3">
          <div
            className={cx(
              "flex items-center gap-3 rounded-2xl bg-linear-to-br from-primary/[0.06] to-accent/[0.12] p-2.5 ring-1 ring-primary/10",
              collapsed && "lg:justify-center lg:bg-transparent lg:p-0 lg:ring-0",
            )}
          >
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-bold text-white shadow-sm">
              {initials(adminEmail)}
            </span>
            <div className={cx("min-w-0 flex-1", collapsed && "lg:hidden")}>
              <p className="truncate text-xs font-bold text-gray-800">{adminEmail}</p>
              <p className="text-[10px] font-bold uppercase tracking-widest text-gray-400">
                Platform administrator
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void handleLogout()}
            disabled={signingOut}
            className={cx(
              "mt-2 flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold text-gray-600 transition-all hover:bg-danger-soft hover:text-danger disabled:cursor-not-allowed disabled:opacity-60",
              collapsed && "lg:justify-center lg:px-0",
            )}
          >
            <LogOut className="h-[18px] w-[18px] shrink-0" aria-hidden />
            <span className={cx(collapsed && "lg:sr-only")}>
              {signingOut ? "Signing out…" : "Sign out"}
            </span>
          </button>
        </div>
      </aside>

      <div
        className={cx(
          "flex min-h-screen flex-col transition-[padding] duration-300 ease-out",
          collapsed ? "lg:pl-[72px]" : "lg:pl-60",
        )}
      >
        <header className="sticky top-0 z-30 flex h-[60px] items-center gap-3 border-b border-gray-200/60 bg-white/95 px-4 backdrop-blur-xl md:h-[68px] md:px-6 lg:px-8">
          <span
            aria-hidden
            className="absolute inset-x-0 top-0 h-px bg-linear-to-r from-primary via-primary/40 to-accent"
          />
          <button
            type="button"
            aria-label="Open navigation"
            aria-expanded={mobileOpen}
            aria-controls="admin-sidebar"
            onClick={() => setMobileOpen(true)}
            className="rounded-xl border border-gray-200 bg-white p-2 text-gray-600 shadow-panel transition-all hover:border-primary/45 hover:bg-primary/5 hover:text-primary active:scale-95 lg:hidden"
          >
            <PanelLeftOpen className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-pressed={collapsed}
            onClick={() => setCollapsed((v) => !v)}
            className="hidden rounded-xl border border-gray-200 bg-white p-2 text-gray-600 shadow-panel transition-all hover:border-primary/45 hover:bg-primary/5 hover:text-primary active:scale-95 lg:inline-flex"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden />
            ) : (
              <PanelLeftClose className="h-4 w-4" aria-hidden />
            )}
          </button>

          <div className="min-w-0 flex-1">
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[0.15em] text-gray-400">
              <span className="hidden sm:inline">Platform admin</span>
              <span aria-hidden className="hidden sm:inline text-gray-300">
                /
              </span>
              <span className="truncate text-primary/80">{current?.group ?? "Overview"}</span>
            </nav>
            <p className="truncate text-sm font-bold tracking-tight text-gray-900 md:text-base">
              {current?.label ?? "Overview"}
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <span className="hidden items-center gap-2 rounded-full bg-primary/[0.06] px-3 py-1.5 text-[10px] font-bold uppercase tracking-widest text-primary/80 ring-1 ring-primary/15 sm:inline-flex">
              Operator console
            </span>
            <span
              className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-xs font-bold text-white shadow-sm"
              title={adminEmail}
              aria-hidden
            >
              {initials(adminEmail)}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-6 md:px-6 md:py-8 lg:px-8">
          {children}
        </main>

        <footer className="mx-auto w-full max-w-[1600px] px-4 pb-6 md:px-6 lg:px-8">
          <p className="border-t border-gray-200/60 pt-4 text-[11px] font-medium text-gray-400">
            Operator console · platform-wide administration, not a workspace dashboard.
          </p>
        </footer>
      </div>
    </div>
  );
}
