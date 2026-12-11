"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  commitSalesImport,
  formatApiErrorMessage,
  listSalesImports,
  uploadSalesImport,
  type SalesImportView,
} from "@/lib/api";

export default function SalesPage() {
  const [items, setItems] = useState<SalesImportView[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await listSalesImports({ page_size: 50 });
      setItems(res.items);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load imports."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onUpload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const file = (e.currentTarget.elements.namedItem("file") as HTMLInputElement).files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      await uploadSalesImport({ file, duplicate_policy: "skip" });
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Upload failed."));
    } finally {
      setBusy(false);
    }
  }

  async function onCommit(id: string) {
    setBusy(true);
    try {
      await commitSalesImport(id);
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Commit failed."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Sales imports</h2>
      <p className="text-sm text-muted">CSV: sku, sale_date, quantity. Preview then commit.</p>
      <form className="card space-y-2" onSubmit={onUpload}>
        <input type="file" name="file" accept=".csv,text/csv" required />
        <button type="submit" className="btn" disabled={busy}>Upload</button>
      </form>
      {loading && <LoadingBlock />}
      {error && <ErrorBlock message={error} onRetry={() => void load()} />}
      {!loading && items.length === 0 && <EmptyBlock title="No imports yet" />}
      <ul className="space-y-2">
        {items.map((imp) => (
          <li key={imp.id} className="card flex flex-wrap items-center justify-between gap-2 !p-4">
            <div>
              <b>{imp.status}</b>
              <p className="text-sm text-muted">{imp.id}</p>
            </div>
            {imp.status === "previewed" && (
              <button type="button" className="btn !py-2" disabled={busy} onClick={() => void onCommit(imp.id)}>
                Commit
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
