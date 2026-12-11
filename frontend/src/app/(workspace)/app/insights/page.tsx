"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  formatApiErrorMessage,
  generateProductExplanation,
  listProducts,
  listRiskSnapshots,
  type ProductView,
  type RiskSnapshotView,
} from "@/lib/api";

export default function InsightsPage() {
  const [products, setProducts] = useState<ProductView[]>([]);
  const [snapshots, setSnapshots] = useState<RiskSnapshotView[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [p, s] = await Promise.all([
        listProducts({ page_size: 50 }),
        listRiskSnapshots({ page_size: 50 }),
      ]);
      setProducts(p.items);
      setSnapshots(s.items);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load insights inputs."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onGenerate(productId: string) {
    setBusy(productId);
    setMessage(null);
    try {
      const res = await generateProductExplanation(productId);
      setMessage(
        res.status === "ready" && res.explanation
          ? res.explanation.content.summary
          : res.message || `Status: ${res.status}`,
      );
    } catch (err) {
      setError(formatApiErrorMessage(err, "Generate failed."));
    } finally {
      setBusy(null);
    }
  }

  if (loading) return <LoadingBlock />;
  if (error) return <ErrorBlock message={error} onRetry={() => void load()} />;

  const withSnap = new Set(snapshots.map((s) => s.product_id));

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Insights</h2>
      <p className="text-sm text-muted">
        External AI (or deterministic fallback) explains persisted risk snapshots. Numbers stay backend-owned.
      </p>
      {message && <p className="card bg-tint text-sm">{message}</p>}
      {products.filter((p) => withSnap.has(p.id)).length === 0 ? (
        <EmptyBlock title="No products with risk snapshots">
          Recalculate risk on a product first.
        </EmptyBlock>
      ) : (
        <ul className="space-y-2">
          {products
            .filter((p) => withSnap.has(p.id))
            .map((p) => (
              <li key={p.id} className="card flex flex-wrap items-center justify-between gap-2 !p-4">
                <Link href={`/app/inventory/${p.id}`} className="font-semibold text-blue">
                  {p.name}
                </Link>
                <button
                  type="button"
                  className="btn !py-2"
                  disabled={busy === p.id}
                  onClick={() => void onGenerate(p.id)}
                >
                  Generate explanation
                </button>
              </li>
            ))}
        </ul>
      )}
    </div>
  );
}
