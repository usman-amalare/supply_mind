"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  acknowledgeAlert,
  formatApiErrorMessage,
  listAlerts,
  resolveAlert,
  type AlertView,
} from "@/lib/api";

export default function AlertsPage() {
  const [items, setItems] = useState<AlertView[]>([]);
  const [status, setStatus] = useState("open");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listAlerts({
        page_size: 50,
        status: status || undefined,
      });
      setItems(res.items);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load alerts."));
    } finally {
      setLoading(false);
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onAck(id: string) {
    setBusyId(id);
    try {
      await acknowledgeAlert(id);
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Acknowledge failed."));
    } finally {
      setBusyId(null);
    }
  }

  async function onResolve(id: string) {
    setBusyId(id);
    try {
      await resolveAlert(id);
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Resolve failed."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Alerts</h2>
      <select
        className="rounded-lg border border-line px-3 py-2"
        value={status}
        onChange={(e) => setStatus(e.target.value)}
        aria-label="Filter status"
      >
        <option value="open">open</option>
        <option value="acknowledged">acknowledged</option>
        <option value="resolved">resolved</option>
        <option value="auto_resolved">auto_resolved</option>
        <option value="">all (no filter)</option>
      </select>
      {loading && <LoadingBlock />}
      {error && <ErrorBlock message={error} onRetry={() => void load()} />}
      {!loading && !error && items.length === 0 && <EmptyBlock title="No alerts in this filter" />}
      <ul className="space-y-3">
        {items.map((a) => (
          <li key={a.id} className="card !p-4">
            <div className="flex flex-wrap justify-between gap-2">
              <div>
                <b>{a.alert_type}</b> · {a.severity} · {a.status}
                <p className="text-sm text-muted">Opened {a.opened_at}</p>
                <Link className="text-sm text-blue" href={`/app/inventory/${a.product_id}`}>
                  View product
                </Link>
              </div>
              <div className="flex gap-2">
                {a.status === "open" && (
                  <button
                    type="button"
                    className="rounded-lg border border-line px-3 py-1 text-sm"
                    disabled={busyId === a.id}
                    onClick={() => void onAck(a.id)}
                  >
                    Acknowledge
                  </button>
                )}
                {(a.status === "open" || a.status === "acknowledged") && (
                  <button
                    type="button"
                    className="btn !py-1 text-sm"
                    disabled={busyId === a.id}
                    onClick={() => void onResolve(a.id)}
                  >
                    Resolve
                  </button>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
