"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  formatApiErrorMessage,
  listProducts,
  listRiskSnapshots,
  type ProductView,
  type RiskSnapshotView,
} from "@/lib/api";

export default function RiskPage() {
  const [snapshots, setSnapshots] = useState<RiskSnapshotView[]>([]);
  const [products, setProducts] = useState<ProductView[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [snap, prod] = await Promise.all([
        listRiskSnapshots({ page_size: 100 }),
        listProducts({ page_size: 100 }),
      ]);
      setSnapshots(snap.items);
      setProducts(prod.items);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load risk data."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const byId = useMemo(() => new Map(products.map((p) => [p.id, p])), [products]);
  const bands = useMemo(() => {
    const c = { high: 0, medium: 0, low: 0, other: 0 };
    for (const s of snapshots) {
      const b = (s.risk_band ?? "").toLowerCase();
      if (b === "high") c.high += 1;
      else if (b === "medium") c.medium += 1;
      else if (b === "low") c.low += 1;
      else c.other += 1;
    }
    return c;
  }, [snapshots]);

  if (loading) return <LoadingBlock />;
  if (error) return <ErrorBlock message={error} onRetry={() => void load()} />;

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Risk analysis</h2>
      <p className="text-sm text-muted">
        Values are from persisted backend risk snapshots. The UI does not recalculate probabilities.
      </p>
      <section className="card">
        <h3 className="font-bold">Distribution</h3>
        <p>High {bands.high} · Medium {bands.medium} · Low {bands.low} · Other {bands.other}</p>
      </section>
      {snapshots.length === 0 ? (
        <EmptyBlock title="No risk snapshots yet">
          Open a product and run recalculate after you have stock and sales evidence.
        </EmptyBlock>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="text-muted">
                <th className="p-2">Product</th>
                <th className="p-2">Band</th>
                <th className="p-2">P(stock-out)</th>
                <th className="p-2">Cover</th>
                <th className="p-2">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {snapshots.map((s) => (
                <tr key={s.id} className="border-t border-line">
                  <td className="p-2">
                    <Link className="text-blue" href={`/app/inventory/${s.product_id}`}>
                      {byId.get(s.product_id)?.name ?? s.product_id}
                    </Link>
                  </td>
                  <td className="p-2">{s.risk_band ?? "—"}</td>
                  <td className="p-2">{s.stockout_probability ?? "unavailable"}</td>
                  <td className="p-2">{s.days_of_cover ?? "—"}</td>
                  <td className="p-2">{s.confidence ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
