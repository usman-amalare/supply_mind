"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  createStockAdjustment,
  formatApiErrorMessage,
  generateProductExplanation,
  getProduct,
  getProductExplanation,
  getProductRisk,
  listStockAdjustments,
  recalculateProductRisk,
  type ExplanationGenerateResponse,
  type ExplanationView,
  type ProductView,
  type RiskSnapshotView,
  type StockAdjustmentView,
} from "@/lib/api";

export default function ProductDetailPage() {
  const params = useParams();
  const productId = String(params.productId ?? "");
  const [product, setProduct] = useState<ProductView | null>(null);
  const [risk, setRisk] = useState<RiskSnapshotView | null>(null);
  const [riskMissing, setRiskMissing] = useState(false);
  const [adjustments, setAdjustments] = useState<StockAdjustmentView[]>([]);
  const [explanation, setExplanation] = useState<
    ExplanationView | ExplanationGenerateResponse | null
  >(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [delta, setDelta] = useState("1");
  const [reason, setReason] = useState<"manual_count" | "correction" | "damage" | "receipt">(
    "manual_count",
  );

  const load = useCallback(async () => {
    setError(null);
    try {
      const p = await getProduct(productId);
      setProduct(p);
      try {
        setRisk(await getProductRisk(productId));
        setRiskMissing(false);
      } catch {
        setRisk(null);
        setRiskMissing(true);
      }
      const adj = await listStockAdjustments(productId, { page_size: 20 });
      setAdjustments(adj.items);
      try {
        setExplanation(await getProductExplanation(productId));
      } catch {
        setExplanation(null);
      }
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load product."));
    }
  }, [productId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onRecalc() {
    setBusy(true);
    try {
      const res = await recalculateProductRisk(productId);
      setRisk(res.snapshot);
      setRiskMissing(false);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Recalculation failed."));
    } finally {
      setBusy(false);
    }
  }

  async function onExplain() {
    setBusy(true);
    try {
      setExplanation(await generateProductExplanation(productId));
    } catch (err) {
      setError(formatApiErrorMessage(err, "Explanation generate failed."));
    } finally {
      setBusy(false);
    }
  }

  async function onAdjust(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const signed =
        reason === "damage"
          ? `-${Math.abs(Number(delta))}`
          : reason === "receipt"
            ? String(Math.abs(Number(delta)))
            : delta;
      await createStockAdjustment(productId, {
        delta: signed,
        reason,
      });
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Stock adjustment failed."));
    } finally {
      setBusy(false);
    }
  }

  if (error && !product) return <ErrorBlock message={error} onRetry={() => void load()} />;
  if (!product) return <LoadingBlock />;

  const explanationView =
    explanation && "content" in explanation
      ? explanation
      : explanation && "explanation" in explanation
        ? explanation.explanation
        : null;
  const explanationContent = explanationView?.content ?? null;

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {error && (
        <p role="alert" className="md:col-span-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      <section className="card">
        <h2 className="font-bold">{product.name}</h2>
        <p className="text-sm text-muted">
          SKU {product.sku} · id {product.id}
        </p>
        <p className="mt-3 text-3xl font-bold">
          {product.current_stock} {product.unit}
        </p>
        <p className="text-sm">Reorder threshold: {product.reorder_threshold}</p>
      </section>

      <section className="card">
        <h2 className="mb-2 font-bold">Risk snapshot</h2>
        {riskMissing && <EmptyBlock title="No risk snapshot yet" />}
        {risk && (
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div>
              <dt className="text-muted">Band</dt>
              <dd className="font-semibold">{risk.risk_band ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-muted">Stock-out probability</dt>
              <dd className="font-semibold">{risk.stockout_probability ?? "unavailable"}</dd>
            </div>
            <div>
              <dt className="text-muted">Days of cover</dt>
              <dd className="font-semibold">{risk.days_of_cover ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-muted">Confidence</dt>
              <dd className="font-semibold">{risk.confidence ?? "—"}</dd>
            </div>
          </dl>
        )}
        <button type="button" className="btn mt-3 !py-2" disabled={busy} onClick={() => void onRecalc()}>
          Recalculate (backend)
        </button>
      </section>

      <section className="card">
        <h2 className="mb-2 font-bold">Stock adjustment</h2>
        <form className="space-y-2" onSubmit={onAdjust}>
          <input
            className="w-full rounded-lg border border-line px-3 py-2"
            value={delta}
            onChange={(e) => setDelta(e.target.value)}
            aria-label="Delta"
          />
          <select
            className="w-full rounded-lg border border-line px-3 py-2"
            value={reason}
            onChange={(e) => setReason(e.target.value as typeof reason)}
          >
            <option value="manual_count">manual_count</option>
            <option value="correction">correction</option>
            <option value="damage">damage</option>
            <option value="receipt">receipt</option>
          </select>
          <button type="submit" className="btn !py-2" disabled={busy}>
            Post adjustment
          </button>
        </form>
      </section>

      <section className="card">
        <h2 className="mb-2 font-bold">Explanation</h2>
        <p className="mb-2 text-xs text-muted">
          AI prose explains backend numbers; it does not recalculate risk.
        </p>
        <button type="button" className="btn mb-3 !py-2" disabled={busy} onClick={() => void onExplain()}>
          Generate explanation
        </button>
        {explanationContent && (
          <div className="rounded-lg bg-tint p-3 text-sm">
            <p className="font-semibold">{explanationContent.summary}</p>
            <p className="mt-2">{explanationContent.explanation}</p>
            <p className="mt-2 text-xs text-muted">source on record via API response</p>
          </div>
        )}
        {!explanationContent && <p className="text-muted">No explanation loaded.</p>}
      </section>

      <section className="card md:col-span-2">
        <h2 className="mb-2 font-bold">Recent stock movements</h2>
        {adjustments.length === 0 ? (
          <p className="text-muted">No adjustments yet.</p>
        ) : (
          <ul className="text-sm">
            {adjustments.map((a) => (
              <li key={a.id} className="border-t border-line py-2">
                {a.created_at}: {a.reason} {a.delta} → balance {a.balance_after}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
