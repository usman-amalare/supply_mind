"use client";

import Link from "next/link";
import { Suspense, useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import { formatApiErrorMessage, listProducts, type ProductView } from "@/lib/api";

export default function InventoryPage() {
  return (
    <Suspense fallback={<LoadingBlock label="Loading inventory…" />}>
      <InventoryList />
    </Suspense>
  );
}

function InventoryList() {
  const router = useRouter();
  const searchParams = useSearchParams();
  // The shell search and the field below both write ?q=, so the URL is the single source.
  const q = searchParams.get("q") ?? "";
  const [term, setTerm] = useState(q);
  const [items, setItems] = useState<ProductView[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listProducts({ page, page_size: 20, q: q.trim() || undefined });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load products."));
    } finally {
      setLoading(false);
    }
  }, [page, q]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setTerm(q);
    setPage(1);
  }, [q]);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = term.trim();
    router.replace(next ? `/app/inventory?q=${encodeURIComponent(next)}` : "/app/inventory");
  }

  const activeQuery = q.trim();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-xl font-bold">Inventory</h2>
        <Link href="/app/products" className="btn !py-2">
          Manage products
        </Link>
      </div>
      <form className="flex flex-wrap gap-2" role="search" onSubmit={submitSearch}>
        <input
          className="min-w-0 flex-1 rounded-lg border border-line px-3 py-2 sm:max-w-xs"
          placeholder="Search SKU or name"
          aria-label="Search products"
          value={term}
          onChange={(event) => setTerm(event.target.value)}
        />
        <button type="submit" className="rounded-lg border border-line px-3 py-2">
          Search
        </button>
      </form>
      {loading && <LoadingBlock />}
      {error && <ErrorBlock message={error} onRetry={() => void load()} />}
      {!loading && !error && items.length === 0 && (
        <EmptyBlock title={activeQuery ? `No products match “${activeQuery}”` : "No products yet"}>
          {activeQuery
            ? "Try a different SKU or name."
            : "Create products during onboarding or from the Products page."}
        </EmptyBlock>
      )}
      {!loading && !error && items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="text-muted">
                <th className="p-2">Product</th>
                <th className="p-2">SKU</th>
                <th className="p-2">Stock</th>
                <th className="p-2">Reorder</th>
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id} className="border-t border-line">
                  <td className="p-2">
                    <Link className="font-semibold text-blue" href={`/app/inventory/${p.id}`}>
                      {p.name}
                    </Link>
                  </td>
                  <td className="p-2">{p.sku}</td>
                  <td className="p-2">
                    {p.current_stock} {p.unit}
                  </td>
                  <td className="p-2">{p.reorder_threshold}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-muted">
            Page {page} · {items.length} of {total}
          </p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              className="rounded-lg border border-line px-3 py-1"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </button>
            <button
              type="button"
              className="rounded-lg border border-line px-3 py-1"
              disabled={page * 20 >= total}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
