"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Fragment, useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  Bell,
  Boxes,
  ChartColumn,
  LayoutGrid,
  Lightbulb,
  LogOut,
  Menu,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  Receipt,
  Search,
  Settings,
  ShoppingCart,
  Truck,
  TriangleAlert,
  X,
  type LucideIcon,
} from "lucide-react";
import { listAlerts } from "@/lib/api";

type NavItem = { label: string; href: string; icon: LucideIcon };

/**
 * Two groups of workspace links, separated by a rule only — no group heading sits
 * above the Overview link. "Reports" stays out until a reports API exists.
 */
const NAV_GROUPS: NavItem[][] = [
  [
    { label: "Overview", href: "/app", icon: LayoutGrid },
    { label: "Inventory", href: "/app/inventory", icon: Boxes },
    { label: "Products", href: "/app/products", icon: Package },
    { label: "Sales", href: "/app/sales", icon: Receipt },
    { label: "Orders", href: "/app/orders", icon: ShoppingCart },
    { label: "Suppliers", href: "/app/suppliers", icon: Truck },
  ],
  [
    { label: "Risk", href: "/app/risk", icon: ChartColumn },
    { label: "Alerts", href: "/app/alerts", icon: TriangleAlert },
    { label: "Insights", href: "/app/insights", icon: Lightbulb },
  ],
];

const SETTINGS: NavItem = { label: "Settings", href: "/app/settings", icon: Settings };
const ALL_ITEMS: NavItem[] = [...NAV_GROUPS.flat(), SETTINGS];
const SIDEBAR_WIDE = "w-[232px]";
const SIDEBAR_NARROW = "w-16";

/** Overview owns `/app` exactly; every other link is a prefix match over its subtree. */
function isActive(path: string, href: string): boolean {
  if (href === "/app") return path === "/app" || path === "/app/";
  return path === href || path.startsWith(`${href}/`);
}

export function Shell({
  children,
  userEmail,
  workspaceName,
  onLogout,
  logoutNote,
}: {
  children: ReactNode;
  userEmail: string;
  workspaceName: string;
  onLogout: () => void | Promise<void>;
  logoutNote?: string | null;
}) {
  const path = usePathname() ?? "";
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [term, setTerm] = useState("");
  const [openAlerts, setOpenAlerts] = useState<number | null>(null);

  const matched = ALL_ITEMS.find((item) => isActive(path, item.href));
  const isOverview = path === "/app" || path === "/app/";

  // Open-alert count for the Alerts badge. A failed request leaves the badge off —
  // the shell never invents a number.
  useEffect(() => {
    let cancelled = false;
    listAlerts({ page: 1, page_size: 1, status: "open" })
      .then((res) => {
        if (!cancelled) setOpenAlerts(res.total);
      })
      .catch(() => {
        if (!cancelled) setOpenAlerts(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    setDrawerOpen(false);
  }, [path]);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawerOpen]);

  async function handleLogout() {
    setSigningOut(true);
    try {
      await onLogout();
    } finally {
      setSigningOut(false);
    }
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const q = term.trim();
    router.push(q ? `/app/inventory?q=${encodeURIComponent(q)}` : "/app/inventory");
  }

  const sidebarBody = (collapsedRail: boolean) => (
    <SidebarBody
      collapsed={collapsedRail}
      path={path}
      workspaceName={workspaceName}
      userEmail={userEmail}
      openAlerts={openAlerts}
      signingOut={signingOut}
      logoutNote={logoutNote}
      onLogout={() => void handleLogout()}
    />
  );

  return (
    <div className="app-scope min-h-screen">
      <aside
        id="app-sidebar"
        aria-label="Workspace navigation"
        className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-app-line bg-white lg:flex ${
          collapsed ? SIDEBAR_NARROW : SIDEBAR_WIDE
        }`}
      >
        {sidebarBody(collapsed)}
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Workspace navigation">
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-app-ink/30"
            onClick={() => setDrawerOpen(false)}
          />
          <aside
            id="app-sidebar-mobile"
            className="absolute inset-y-0 left-0 flex w-[260px] flex-col border-r border-app-line bg-white"
          >
            <div className="flex justify-end p-2">
              <button
                type="button"
                autoFocus
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation"
                className="grid h-8 w-8 place-items-center rounded-md text-app-muted hover:bg-app-canvas"
              >
                <X size={18} />
              </button>
            </div>
            {sidebarBody(false)}
          </aside>
        </div>
      )}

      <div className={collapsed ? "lg:pl-16" : "lg:pl-[232px]"}>
        <header className="sticky top-0 z-20 flex items-center gap-2 border-b border-app-line bg-white px-3 py-2 lg:px-5">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            aria-label="Open navigation"
            aria-expanded={drawerOpen}
            aria-controls="app-sidebar-mobile"
            className="grid h-9 w-9 place-items-center rounded-md text-app-muted hover:bg-app-canvas lg:hidden"
          >
            <Menu size={20} />
          </button>
          <button
            type="button"
            onClick={() => setCollapsed((value) => !value)}
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
            aria-expanded={!collapsed}
            aria-controls="app-sidebar"
            className="hidden h-9 w-9 place-items-center rounded-md text-app-muted hover:bg-app-canvas lg:grid"
          >
            {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>

          <form role="search" onSubmit={submitSearch} className="relative ml-1 w-full max-w-xs">
            <Search
              size={16}
              aria-hidden="true"
              className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-app-muted"
            />
            <input
              type="search"
              name="q"
              value={term}
              onChange={(event) => setTerm(event.target.value)}
              placeholder="Search products"
              aria-label="Search products"
              className="w-full rounded-md border border-app-line bg-white py-1.5 pl-8 pr-3 text-sm placeholder:text-app-muted"
            />
          </form>

          <Link
            href="/app/alerts"
            aria-label={openAlerts ? `Alerts, ${openAlerts} open` : "Alerts"}
            className="relative ml-auto grid h-9 w-9 place-items-center rounded-md text-app-muted hover:bg-app-canvas"
          >
            <Bell size={18} aria-hidden="true" />
            {openAlerts ? (
              <span className="absolute right-0.5 top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-app-high px-1 text-[10px] font-semibold text-white">
                {openAlerts > 99 ? "99+" : openAlerts}
              </span>
            ) : null}
          </Link>
        </header>

        <main className="mx-auto w-full max-w-6xl px-4 py-6 lg:px-8">
          {/*
            The page title lives in the content, not the top bar. Overview renders its own
            visible <h1>; other screens keep a single screen-reader h1 so the outline holds.
          */}
          {!isOverview && matched && <h1 className="sr-only">{matched.label}</h1>}
          {children}
        </main>
      </div>
    </div>
  );
}

function SidebarBody({
  collapsed,
  path,
  workspaceName,
  userEmail,
  openAlerts,
  signingOut,
  logoutNote,
  onLogout,
}: {
  collapsed: boolean;
  path: string;
  workspaceName: string;
  userEmail: string;
  openAlerts: number | null;
  signingOut: boolean;
  logoutNote?: string | null;
  onLogout: () => void;
}) {
  return (
    <>
      <div className={collapsed ? "flex justify-center py-4" : "px-4 py-4"}>
        {collapsed ? (
          <span
            aria-hidden="true"
            className="grid h-8 w-8 place-items-center rounded-md bg-app-accent text-xs font-bold text-white"
          >
            SM
          </span>
        ) : (
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">SupplyMind</p>
            <p className="truncate text-xs text-app-muted" title={workspaceName}>
              {workspaceName}
            </p>
          </div>
        )}
      </div>

      <nav aria-label="Application" className="flex flex-1 flex-col gap-0.5 overflow-y-auto px-2 pb-2">
        {NAV_GROUPS.map((group, index) => (
          <Fragment key={index}>
            {index > 0 && <hr className="my-2 border-app-line" />}
            {group.map((item) => (
              <NavLink
                key={item.href}
                item={item}
                collapsed={collapsed}
                path={path}
                badge={item.href === "/app/alerts" ? openAlerts : null}
              />
            ))}
          </Fragment>
        ))}
      </nav>

      <div className="border-t border-app-line px-2 py-2">
        <NavLink item={SETTINGS} collapsed={collapsed} path={path} badge={null} />
        {collapsed ? (
          <div className="mt-1 flex justify-center">
            <button
              type="button"
              onClick={onLogout}
              disabled={signingOut}
              aria-label="Sign out"
              title="Sign out"
              className="grid h-9 w-9 place-items-center rounded-md text-app-muted hover:bg-app-canvas"
            >
              <LogOut size={18} />
            </button>
          </div>
        ) : (
          <div className="mt-1 px-2.5">
            <p className="truncate text-xs text-app-muted" title={userEmail}>
              {userEmail}
            </p>
            <button
              type="button"
              onClick={onLogout}
              disabled={signingOut}
              className="mt-1.5 inline-flex items-center gap-2 rounded-md py-1 text-sm font-medium text-app-ink hover:text-app-accent"
            >
              <LogOut size={16} aria-hidden="true" />
              {signingOut ? "Signing out…" : "Sign out"}
            </button>
            {logoutNote && (
              <p role="status" className="mt-2 text-xs text-app-medium">
                {logoutNote}
              </p>
            )}
          </div>
        )}
      </div>
    </>
  );
}

function NavLink({
  item,
  collapsed,
  path,
  badge,
}: {
  item: NavItem;
  collapsed: boolean;
  path: string;
  badge: number | null;
}) {
  const active = isActive(path, item.href);
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      aria-current={active ? "page" : undefined}
      title={collapsed ? item.label : undefined}
      className={`flex items-center gap-2.5 rounded-md py-2 text-sm font-medium hover:bg-app-canvas hover:text-app-ink ${
        collapsed ? "justify-center px-0" : "px-2.5"
      } ${active ? "bg-app-accent-soft text-app-accent" : "text-app-muted"}`}
    >
      <Icon size={18} aria-hidden="true" />
      {collapsed ? (
        <>
          <span className="sr-only">{item.label}</span>
          {badge ? <span className="sr-only">, {badge} open</span> : null}
        </>
      ) : (
        <>
          <span className="truncate">{item.label}</span>
          {badge ? (
            <span className="ml-auto rounded-full bg-app-canvas px-1.5 py-0.5 text-xs font-semibold text-app-muted">
              {badge}
            </span>
          ) : null}
        </>
      )}
    </Link>
  );
}
