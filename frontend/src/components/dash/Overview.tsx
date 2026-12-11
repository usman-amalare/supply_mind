"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowRight, Check, Circle } from "lucide-react";
import {
  formatApiErrorMessage,
  listAlerts,
  listProducts,
  listRiskSnapshots,
  listSalesImports,
  listVendors,
  type AlertView,
  type ProductView,
  type RiskSnapshotView,
} from "@/lib/api";

type Res<T> =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: T };

/**
 * One independent request per section, so a slow or failing section does not blank the page.
 * `loader` must be stable (useCallback) — it is an effect dependency.
 */
function useResource<T>(loader: () => Promise<T>): [Res<T>, () => void] {
  const [state, setState] = useState<Res<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    loader().then(
      (data) => {
        if (!cancelled) setState({ status: "ready", data });
      },
      (err: unknown) => {
        if (!cancelled) {
          setState({
            status: "error",
            message: formatApiErrorMessage(err, "Could not load this section."),
          });
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, [loader, attempt]);

  return [state, () => setAttempt((n) => n + 1)];
}

const BAND_RANK: Record<string, number> = { critical: 0, high: 1, medium: 2, low: 3 };
const BAND_LABEL: Record<string, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};
const BAND_CLASS: Record<string, string> = {
  critical: "bg-app-critical/10 text-app-critical",
  high: "bg-app-high/10 text-app-high",
  medium: "bg-app-medium-soft text-app-medium",
  low: "bg-app-low-soft text-app-low",
};
const BAND_BAR: Record<string, string> = {
  critical: "var(--color-app-critical)",
  high: "var(--color-app-high)",
  medium: "var(--color-app-medium)",
  low: "var(--color-app-low)",
};
const DISTRIBUTION_ORDER = ["critical", "high", "medium", "low"];

const quantityFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });

function formatQuantity(value: number): string {
  return Number.isFinite(value) ? quantityFormat.format(value) : "—";
}

function formatDays(value: string | null): string {
  if (value === null) return "—";
  const days = Number(value);
  if (!Number.isFinite(days)) return "—";
  return `${quantityFormat.format(Math.round(days * 10) / 10)} days`;
}

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

function alertLabel(type: string): string {
  if (type === "stockout_risk") return "Stock-out risk";
  if (type === "reorder_point_reached") return "Reorder point reached";
  return type.split("_").join(" ");
}

function bandOf(snapshot: RiskSnapshotView): string {
  return (snapshot.risk_band ?? "").toLowerCase();
}

/** The newest snapshot per product; the API list is not guaranteed to be ordered per product. */
function latestByProduct(snapshots: RiskSnapshotView[]): Map<string, RiskSnapshotView> {
  const latest = new Map<string, RiskSnapshotView>();
  for (const snapshot of snapshots) {
    const current = latest.get(snapshot.product_id);
    const isNewer =
      !current || new Date(snapshot.computed_at).getTime() >= new Date(current.computed_at).getTime();
    if (isNewer) latest.set(snapshot.product_id, snapshot);
  }
  return latest;
}

export function Overview() {
  const loadProducts = useCallback(() => listProducts({ page: 1, page_size: 100 }), []);
  const loadVendors = useCallback(() => listVendors({ page: 1, page_size: 1 }), []);
  const loadAlerts = useCallback(() => listAlerts({ page: 1, page_size: 20, status: "open" }), []);
  const loadRisk = useCallback(() => listRiskSnapshots({ page: 1, page_size: 100 }), []);
  const loadSales = useCallback(() => listSalesImports({ page: 1, page_size: 100 }), []);

  const [products, retryProducts] = useResource(loadProducts);
  const [vendors, retryVendors] = useResource(loadVendors);
  const [alerts, retryAlerts] = useResource(loadAlerts);
  const [risk, retryRisk] = useResource(loadRisk);
  const [sales, retrySales] = useResource(loadSales);

  const productNames = useMemo(() => {
    if (products.status !== "ready") return new Map<string, string>();
    return new Map(products.data.items.map((product) => [product.id, product.name]));
  }, [products]);

  /**
   * High and medium risk only (critical ranks above high), highest first, then least days of
   * cover, then name. "Restock" is used when the backend marks the reorder point as reached;
   * otherwise the product is flagged for a human "Review".
   */
  const attention = useMemo(() => {
    if (products.status !== "ready" || risk.status !== "ready") return [];
    const latest = latestByProduct(risk.data.items);
    return products.data.items
      .map((product) => ({ product, snapshot: latest.get(product.id) }))
      .filter(
        (row): row is { product: ProductView; snapshot: RiskSnapshotView } =>
          row.snapshot !== undefined,
      )
      .map((row) => ({ ...row, band: bandOf(row.snapshot) }))
      .filter((row) => row.band === "critical" || row.band === "high" || row.band === "medium")
      .sort((a, b) => {
        const rank = BAND_RANK[a.band] - BAND_RANK[b.band];
        if (rank !== 0) return rank;
        const coverA =
          a.snapshot.days_of_cover === null ? Number.POSITIVE_INFINITY : Number(a.snapshot.days_of_cover);
        const coverB =
          b.snapshot.days_of_cover === null ? Number.POSITIVE_INFINITY : Number(b.snapshot.days_of_cover);
        if (coverA !== coverB) return coverA - coverB;
        return a.product.name.localeCompare(b.product.name);
      })
      .slice(0, 10);
  }, [products, risk]);

  const distribution = useMemo(() => {
    if (risk.status !== "ready") return null;
    const counts = new Map<string, number>();
    for (const snapshot of latestByProduct(risk.data.items).values()) {
      const band = bandOf(snapshot);
      if (band in BAND_LABEL) counts.set(band, (counts.get(band) ?? 0) + 1);
    }
    let total = 0;
    for (const count of counts.values()) total += count;
    return { counts, total };
  }, [risk]);

  const units =
    products.status === "ready"
      ? products.data.items.reduce((sum, product) => sum + Number(product.current_stock || 0), 0)
      : null;
  const unitsComplete =
    products.status === "ready" && products.data.total <= products.data.items.length;

  const summary: { label: string; value: string; note?: string }[] = [
    {
      label: "Products",
      value: products.status === "ready" ? formatQuantity(products.data.total) : "—",
    },
    {
      label: "Units in stock",
      value: units === null ? "—" : `${formatQuantity(units)}${unitsComplete ? "" : "+"}`,
      note: unitsComplete ? undefined : "Sum of the first 100 products; the workspace has more.",
    },
    {
      label: "Open alerts",
      value: alerts.status === "ready" ? formatQuantity(alerts.data.total) : "—",
    },
    {
      label: "Suppliers",
      value: vendors.status === "ready" ? formatQuantity(vendors.data.total) : "—",
    },
  ];

  const summaryFailed = [products, vendors, alerts].some((res) => res.status === "error");

  /**
   * A step is ticked only from a live response. A request that has not answered — or that failed —
   * leaves the step unticked and, on failure, says the check did not run.
   */
  const checks: { label: string; hint: string; href: string; done: boolean }[] = [
    {
      label: "Add a supplier",
      hint:
        vendors.status === "error"
          ? "Could not check automatically — open Suppliers to confirm."
          : "Suppliers carry the lead times the risk engine uses.",
      href: "/app/suppliers",
      done: vendors.status === "ready" && vendors.data.total > 0,
    },
    {
      label: "Add a product",
      hint:
        products.status === "error"
          ? "Could not check automatically — open Products to confirm."
          : "Products hold stock, reorder thresholds and supplier links.",
      href: "/app/products",
      done: products.status === "ready" && products.data.total > 0,
    },
    {
      label: "Record sales",
      hint:
        sales.status === "error"
          ? "Could not check automatically — open Sales to confirm."
          : "A committed sales import is what the engine measures demand from.",
      href: "/app/sales",
      done: sales.status === "ready" && sales.data.items.some((item) => item.status === "committed"),
    },
    {
      label: "Calculate risk",
      hint:
        risk.status === "error"
          ? "Could not check automatically — open Risk to confirm."
          : "Run risk on a product to get a band and days of cover.",
      href: "/app/risk",
      done: risk.status === "ready" && risk.data.total > 0,
    },
  ];
  const checksDone = checks.filter((check) => check.done).length;
  const checksResolved = [products, vendors, sales, risk].every((res) => res.status !== "loading");
  const showChecklist = checksResolved && checksDone < checks.length;
  const checksFailed = [products, vendors, sales, risk].some((res) => res.status === "error");

  const primary =
    products.status === "ready" && products.data.total === 0
      ? { href: "/app/products", label: "Add product" }
      : { href: "/app/sales", label: "Record sale" };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight text-app-ink">Overview</h1>
        <Link href={primary.href} className="app-btn">
          {primary.label}
        </Link>
      </div>

      <section aria-label="Workspace summary" className="overflow-hidden rounded-lg border border-app-line">
        <dl className="grid grid-cols-2 gap-px bg-app-line sm:grid-cols-4">
          {summary.map((cell) => (
            <div key={cell.label} className="bg-white p-3" title={cell.note}>
              <dt className="text-xs text-app-muted">{cell.label}</dt>
              <dd className="mt-0.5 text-xl font-semibold text-app-ink">{cell.value}</dd>
            </div>
          ))}
        </dl>
      </section>

      {summaryFailed && (
        <p role="alert" className="text-sm text-app-medium">
          Some summary figures could not be loaded.{" "}
          <button
            type="button"
            className="font-semibold underline"
            onClick={() => {
              retryProducts();
              retryVendors();
              retryAlerts();
            }}
          >
            Try again
          </button>
        </p>
      )}

      {showChecklist && (
        <section aria-labelledby="setup-heading" className="app-card p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="setup-heading" className="text-base font-semibold text-app-ink">
              Finish setting up
            </h2>
            <p className="text-xs text-app-muted">
              {checksDone} of {checks.length} done
            </p>
          </div>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2">
            {checks.map((check) => (
              <li key={check.label} className="flex items-start gap-2">
                {check.done ? (
                  <Check size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-app-low" />
                ) : (
                  <Circle size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-app-muted" />
                )}
                <div className="min-w-0">
                  <Link
                    href={check.href}
                    className={`text-sm font-medium hover:underline ${
                      check.done ? "text-app-muted line-through" : "text-app-accent"
                    }`}
                  >
                    <span className="sr-only">{check.done ? "Done: " : "Not done: "}</span>
                    {check.label}
                  </Link>
                  <p className="text-xs text-app-muted">{check.hint}</p>
                </div>
              </li>
            ))}
          </ul>
          {checksFailed && (
            <button
              type="button"
              className="mt-3 text-xs font-semibold text-app-accent underline"
              onClick={() => {
                retryProducts();
                retryVendors();
                retrySales();
                retryRisk();
              }}
            >
              Check again
            </button>
          )}
        </section>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <section aria-labelledby="attention-heading" className="app-card p-4 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="attention-heading" className="text-base font-semibold text-app-ink">
              Needs attention
            </h2>
            <Link href="/app/inventory" className="text-sm font-medium text-app-accent hover:underline">
              Inventory
            </Link>
          </div>
          <p className="mt-1 text-xs text-app-muted">
            Restock means the latest snapshot marks the reorder point as reached. Review means risk
            is elevated while stock is still above it.
          </p>

          {(products.status === "loading" || risk.status === "loading") && (
            <p role="status" className="py-6 text-sm text-app-muted">
              Loading products at risk…
            </p>
          )}

          {(products.status === "error" || risk.status === "error") && (
            <p role="alert" className="py-6 text-sm text-app-medium">
              Could not load products and risk snapshots from the API.{" "}
              <button
                type="button"
                className="font-semibold underline"
                onClick={() => {
                  retryProducts();
                  retryRisk();
                }}
              >
                Try again
              </button>
            </p>
          )}

          {products.status === "ready" && risk.status === "ready" && attention.length === 0 && (
            <p className="py-6 text-sm text-app-muted">
              {risk.data.total === 0 ? (
                <>
                  No risk calculated yet. Open a product to calculate it, or{" "}
                  <Link href="/app/products" className="font-semibold text-app-accent hover:underline">
                    view products
                  </Link>
                  .
                </>
              ) : (
                <>
                  Nothing is at high or medium risk in the latest snapshots.{" "}
                  <Link href="/app/risk" className="font-semibold text-app-accent hover:underline">
                    View risk
                  </Link>
                  .
                </>
              )}
            </p>
          )}

          {products.status === "ready" && risk.status === "ready" && attention.length > 0 && (
            <>
              <ul className="mt-3 divide-y divide-app-line sm:hidden">
                {attention.map((row) => (
                  <li key={row.product.id} className="py-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <Link
                          href={`/app/inventory/${row.product.id}`}
                          className="font-medium text-app-ink hover:underline"
                        >
                          {row.product.name}
                        </Link>
                        <p className="text-xs text-app-muted">{row.product.sku}</p>
                      </div>
                      <BandBadge band={row.band} />
                    </div>
                    <dl className="mt-2 grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <dt className="text-app-muted">Stock</dt>
                        <dd className="text-app-ink">
                          {formatQuantity(Number(row.product.current_stock || 0))} {row.product.unit}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-app-muted">Next action</dt>
                        <dd>
                          <RowAction row={row} />
                        </dd>
                      </div>
                    </dl>
                  </li>
                ))}
              </ul>

              <table className="mt-3 hidden w-full text-left sm:table">
                <caption className="sr-only">
                  Products at high, critical or medium risk in their latest snapshot
                </caption>
                <thead>
                  <tr className="border-b border-app-line text-xs font-medium uppercase tracking-wide text-app-muted">
                    <th scope="col" className="py-2 pr-3">
                      Product
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Stock
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Risk
                    </th>
                    <th scope="col" className="py-2">
                      Next action
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {attention.map((row) => (
                    <tr key={row.product.id} className="border-b border-app-line last:border-0">
                      <td className="py-3 pr-3 align-top">
                        <Link
                          href={`/app/inventory/${row.product.id}`}
                          className="font-medium text-app-ink hover:underline"
                        >
                          {row.product.name}
                        </Link>
                        <p className="text-xs text-app-muted">{row.product.sku}</p>
                      </td>
                      <td className="py-3 pr-3 align-top">
                        <span className="text-sm text-app-ink">
                          {formatQuantity(Number(row.product.current_stock || 0))} {row.product.unit}
                        </span>
                        <p className="text-xs text-app-muted">
                          Reorder at {formatQuantity(Number(row.product.reorder_threshold || 0))}
                        </p>
                      </td>
                      <td className="py-3 pr-3 align-top">
                        <BandBadge band={row.band} />
                        <p className="mt-1 text-xs text-app-muted">
                          {row.snapshot.reorder_point_reached
                            ? "Reorder point reached"
                            : `Cover ${formatDays(row.snapshot.days_of_cover)}`}
                        </p>
                      </td>
                      <td className="py-3 align-top">
                        <RowAction row={row} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </section>

        <div className="space-y-4">
          <section aria-labelledby="alerts-heading" className="app-card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="alerts-heading" className="text-base font-semibold text-app-ink">
                Open alerts
              </h2>
              <Link href="/app/alerts" className="text-sm font-medium text-app-accent hover:underline">
                Alerts
              </Link>
            </div>

            {alerts.status === "loading" && (
              <p role="status" className="mt-2 text-sm text-app-muted">
                Loading…
              </p>
            )}

            {alerts.status === "error" && (
              <p role="alert" className="mt-2 text-sm text-app-medium">
                Could not load alerts.{" "}
                <button type="button" className="font-semibold underline" onClick={retryAlerts}>
                  Try again
                </button>
              </p>
            )}

            {alerts.status === "ready" && alerts.data.items.length === 0 && (
              <p className="mt-2 text-sm text-app-muted">No open alerts.</p>
            )}

            {alerts.status === "ready" && alerts.data.items.length > 0 && (
              <ul className="mt-2 divide-y divide-app-line">
                {alerts.data.items.slice(0, 5).map((alert) => (
                  <AlertRow key={alert.id} alert={alert} productName={productNames.get(alert.product_id)} />
                ))}
              </ul>
            )}

            {alerts.status === "ready" && alerts.data.total > alerts.data.items.length && (
              <p className="mt-2 text-xs text-app-muted">
                {formatQuantity(alerts.data.total - alerts.data.items.length)} more open.
              </p>
            )}
          </section>

          <section aria-labelledby="risk-heading" className="app-card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="risk-heading" className="text-base font-semibold text-app-ink">
                Risk distribution
              </h2>
              <Link href="/app/risk" className="text-sm font-medium text-app-accent hover:underline">
                Risk
              </Link>
            </div>

            {risk.status === "loading" && (
              <p role="status" className="mt-2 text-sm text-app-muted">
                Loading…
              </p>
            )}

            {risk.status === "error" && (
              <p role="alert" className="mt-2 text-sm text-app-medium">
                Could not load risk snapshots.{" "}
                <button type="button" className="font-semibold underline" onClick={retryRisk}>
                  Try again
                </button>
              </p>
            )}

            {risk.status === "ready" && distribution && distribution.total === 0 && (
              <p className="mt-2 text-sm text-app-muted">No risk calculated yet.</p>
            )}

            {risk.status === "ready" && distribution && distribution.total > 0 && (
              <>
                <ul className="mt-3 space-y-2">
                  {DISTRIBUTION_ORDER.map((band) => {
                    const count = distribution.counts.get(band) ?? 0;
                    if (count === 0) return null;
                    return (
                      <li key={band}>
                        <div className="flex items-baseline justify-between gap-2 text-sm">
                          <span className="font-medium text-app-ink">{BAND_LABEL[band]}</span>
                          <span className="text-app-muted">{formatQuantity(count)}</span>
                        </div>
                        <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-app-canvas">
                          <div
                            className="h-full rounded-full"
                            style={{
                              width: `${Math.round((count / distribution.total) * 100)}%`,
                              background: BAND_BAR[band],
                            }}
                          />
                        </div>
                      </li>
                    );
                  })}
                </ul>
                <p className="mt-3 text-xs text-app-muted">
                  Based on each product&apos;s latest risk snapshot.
                </p>
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

function BandBadge({ band }: { band: string }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-semibold ${
        BAND_CLASS[band] ?? "bg-app-canvas text-app-muted"
      }`}
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
      {BAND_LABEL[band] ?? band}
    </span>
  );
}

function RowAction({
  row,
}: {
  row: { product: ProductView; snapshot: RiskSnapshotView };
}) {
  return (
    <Link
      href={`/app/inventory/${row.product.id}`}
      className="inline-flex items-center gap-1 text-sm font-semibold text-app-accent hover:underline"
    >
      {row.snapshot.reorder_point_reached ? "Restock" : "Review"}
      <ArrowRight size={14} aria-hidden="true" />
    </Link>
  );
}

function AlertRow({ alert, productName }: { alert: AlertView; productName?: string }) {
  return (
    <li className="flex items-start justify-between gap-3 py-2 first:pt-0">
      <div className="min-w-0">
        <p className="text-sm font-medium text-app-ink">{alertLabel(alert.alert_type)}</p>
        <p className="truncate text-xs text-app-muted">
          {productName ? `${productName} · ` : ""}
          {formatDate(alert.opened_at)}
        </p>
      </div>
      <span className="shrink-0 rounded-md bg-app-canvas px-1.5 py-0.5 text-xs font-medium text-app-muted">
        {alert.severity}
      </span>
    </li>
  );
}
