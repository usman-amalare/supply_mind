"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  archiveVendor,
  createVendor,
  formatApiErrorMessage,
  getVendorDeliveryPerformance,
  listVendors,
  type VendorDeliveryPerformance,
  type VendorView,
} from "@/lib/api";

export default function SuppliersPage() {
  const [items, setItems] = useState<VendorView[]>([]);
  const [perf, setPerf] = useState<Record<string, VendorDeliveryPerformance | string>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState("");
  const [lead, setLead] = useState("14");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listVendors({ page_size: 100 });
      setItems(res.items);
      const next: Record<string, VendorDeliveryPerformance | string> = {};
      await Promise.all(
        res.items.map(async (v) => {
          try {
            next[v.id] = await getVendorDeliveryPerformance(v.id);
          } catch {
            next[v.id] = "unavailable";
          }
        }),
      );
      setPerf(next);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load suppliers."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    try {
      await createVendor({
        name: name.trim(),
        typical_lead_time_days: Number(lead) || 0,
        imports_goods: false,
      });
      setName("");
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Create failed."));
    }
  }

  async function onArchive(id: string) {
    if (!confirm("Archive this supplier?")) return;
    try {
      await archiveVendor(id);
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Archive failed."));
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Suppliers</h2>
      <form className="card flex flex-wrap gap-2" onSubmit={onCreate}>
        <input
          className="rounded-lg border border-line px-3 py-2"
          placeholder="Name"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="w-28 rounded-lg border border-line px-3 py-2"
          type="number"
          min={0}
          value={lead}
          onChange={(e) => setLead(e.target.value)}
          aria-label="Lead days"
        />
        <button type="submit" className="btn !py-2">
          Add supplier
        </button>
      </form>
      {loading && <LoadingBlock />}
      {error && <ErrorBlock message={error} onRetry={() => void load()} />}
      {!loading && items.length === 0 && <EmptyBlock title="No suppliers" />}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {items.map((v) => {
          const p = perf[v.id];
          return (
            <article key={v.id} className="card">
              <h3 className="font-bold">{v.name}</h3>
              <p className="text-sm">Lead time: {v.typical_lead_time_days} days</p>
              {typeof p === "string" ? (
                <p className="text-sm text-muted">Delivery performance: {p}</p>
              ) : p ? (
                <p className="text-sm text-muted">
                  Evidence: {p.evidence_status}
                  {p.on_time_rate != null ? ` · on-time ${p.on_time_rate}` : ""}
                </p>
              ) : null}
              <button
                type="button"
                className="mt-3 rounded-lg border border-line px-3 py-1 text-sm"
                onClick={() => void onArchive(v.id)}
              >
                Archive
              </button>
            </article>
          );
        })}
      </div>
    </div>
  );
}
