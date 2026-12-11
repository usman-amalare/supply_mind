"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  archiveProduct,
  createProduct,
  formatApiErrorMessage,
  listProducts,
  listVendors,
  setProductVendor,
  type ProductView,
} from "@/lib/api";

export default function ProductsPage() {
  const [items, setItems] = useState<ProductView[]>([]);
  const [vendorId, setVendorId] = useState("");
  const [vendors, setVendors] = useState<{ id: string; name: string }[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [stock, setStock] = useState("0");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [p, v] = await Promise.all([
        listProducts({ page_size: 100 }),
        listVendors({ page_size: 100 }),
      ]);
      setItems(p.items);
      setVendors(v.items.map((x) => ({ id: x.id, name: x.name })));
      if (v.items[0] && !vendorId) setVendorId(v.items[0].id);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load products."));
    } finally {
      setLoading(false);
    }
  }, [vendorId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    try {
      const product = await createProduct({
        sku: sku.trim(),
        name: name.trim(),
        unit: "unit",
        reorder_threshold: "10",
        current_stock: stock || "0",
      });
      if (vendorId) await setProductVendor(product.id, "primary", vendorId);
      setSku("");
      setName("");
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Create failed."));
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Products</h2>
      <form className="card grid gap-2 md:grid-cols-2" onSubmit={onCreate}>
        <input className="rounded-lg border border-line px-3 py-2" placeholder="SKU" required value={sku} onChange={(e) => setSku(e.target.value)} />
        <input className="rounded-lg border border-line px-3 py-2" placeholder="Name" required value={name} onChange={(e) => setName(e.target.value)} />
        <input className="rounded-lg border border-line px-3 py-2" placeholder="Opening stock" value={stock} onChange={(e) => setStock(e.target.value)} />
        <select className="rounded-lg border border-line px-3 py-2" value={vendorId} onChange={(e) => setVendorId(e.target.value)}>
          {vendors.map((v) => (
            <option key={v.id} value={v.id}>{v.name}</option>
          ))}
        </select>
        <button type="submit" className="btn md:col-span-2">Create product</button>
      </form>
      {loading && <LoadingBlock />}
      {error && <ErrorBlock message={error} onRetry={() => void load()} />}
      {!loading && items.length === 0 && <EmptyBlock title="No products" />}
      <ul className="space-y-2">
        {items.map((p) => (
          <li key={p.id} className="card flex flex-wrap items-center justify-between gap-2 !p-4">
            <div>
              <Link className="font-semibold text-blue" href={`/app/inventory/${p.id}`}>{p.name}</Link>
              <p className="text-sm text-muted">{p.sku} · stock {p.current_stock}</p>
            </div>
            <button type="button" className="rounded-lg border border-line px-3 py-1 text-sm" onClick={() => void archiveProduct(p.id).then(load)}>
              Archive
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
