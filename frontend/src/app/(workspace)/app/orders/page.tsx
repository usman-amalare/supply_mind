"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  cancelOrder,
  createOrder,
  formatApiErrorMessage,
  listOrders,
  listProducts,
  listVendors,
  type OrderView,
} from "@/lib/api";

export default function OrdersPage() {
  const [items, setItems] = useState<OrderView[]>([]);
  const [vendors, setVendors] = useState<{ id: string; name: string }[]>([]);
  const [products, setProducts] = useState<{ id: string; name: string }[]>([]);
  const [vendorId, setVendorId] = useState("");
  const [productId, setProductId] = useState("");
  const [qty, setQty] = useState("10");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [o, v, p] = await Promise.all([
        listOrders({ page_size: 50 }),
        listVendors({ page_size: 100 }),
        listProducts({ page_size: 100 }),
      ]);
      setItems(o.items);
      setVendors(v.items.map((x) => ({ id: x.id, name: x.name })));
      setProducts(p.items.map((x) => ({ id: x.id, name: x.name })));
      if (v.items[0]) setVendorId(v.items[0].id);
      if (p.items[0]) setProductId(p.items[0].id);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load orders."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    const today = new Date().toISOString().slice(0, 10);
    const expected = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10);
    try {
      await createOrder({
        vendor_id: vendorId,
        order_date: today,
        expected_date: expected,
        lines: [{ product_id: productId, qty_ordered: qty }],
      });
      await load();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Create order failed."));
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Orders</h2>
      <p className="text-sm text-muted">Record-keeping only — no automatic purchasing.</p>
      <form className="card grid gap-2 md:grid-cols-2" onSubmit={onCreate}>
        <select className="rounded-lg border border-line px-3 py-2" value={vendorId} onChange={(e) => setVendorId(e.target.value)}>
          {vendors.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
        </select>
        <select className="rounded-lg border border-line px-3 py-2" value={productId} onChange={(e) => setProductId(e.target.value)}>
          {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <input className="rounded-lg border border-line px-3 py-2" value={qty} onChange={(e) => setQty(e.target.value)} aria-label="Qty" />
        <button type="submit" className="btn">Create order</button>
      </form>
      {loading && <LoadingBlock />}
      {error && <ErrorBlock message={error} onRetry={() => void load()} />}
      {!loading && items.length === 0 && <EmptyBlock title="No orders" />}
      <ul className="space-y-2">
        {items.map((o) => (
          <li key={o.id} className="card flex flex-wrap justify-between gap-2 !p-4">
            <div>
              <b>{o.status}</b>
              <p className="text-sm text-muted">{o.id} · ordered {o.order_date}</p>
            </div>
            {o.status === "open" && (
              <button type="button" className="rounded-lg border border-line px-3 py-1 text-sm" onClick={() => void cancelOrder(o.id).then(load).catch((err) => setError(formatApiErrorMessage(err, "Cancel failed.")))}>
                Cancel
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
