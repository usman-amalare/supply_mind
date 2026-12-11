"use client";

import Link from "next/link";
import { useState } from "react";
import { items, type Item } from "./demo";
import { Badge } from "./ui";

type Key = "name" | "stock" | "cover" | "score";
const cols: [Key | null, string][] = [
  ["name", "Product"],
  [null, "SKU"],
  ["stock", "Stock"],
  ["cover", "Days of cover"],
  ["score", "Risk"],
  [null, "Evidence"],
  [null, "Updated"],
];
const field = "rounded-lg border border-line bg-white px-3 py-2";

export function ProductTable() {
  const [q, setQ] = useState("");
  const [risk, setRisk] = useState("");
  const [cat, setCat] = useState("");
  const [sort, setSort] = useState<{ key: Key; dir: 1 | -1 }>({ key: "score", dir: -1 });
  const rows = items
    .filter(
      (p: Item) =>
        `${p.name} ${p.sku}`.toLowerCase().includes(q.toLowerCase()) &&
        (!risk || p.risk === risk) &&
        (!cat || p.category === cat),
    )
    .sort((a, b) => (a[sort.key] > b[sort.key] ? 1 : -1) * sort.dir);

  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2">
        <input
          className={field}
          aria-label="Search products or SKU"
          placeholder="Search products or SKU"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select
          className={field}
          aria-label="Filter by risk"
          value={risk}
          onChange={(e) => setRisk(e.target.value)}
        >
          <option value="">All risk bands</option>
          {["High", "Medium", "Low"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <select
          className={field}
          aria-label="Filter by category"
          value={cat}
          onChange={(e) => setCat(e.target.value)}
        >
          <option value="">All categories</option>
          {[...new Set(items.map((p) => p.category))].map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full whitespace-nowrap text-left text-sm">
          <thead>
            <tr className="text-muted">
              {cols.map(([k, l]) => (
                <th
                  key={l}
                  className="p-2 font-medium"
                  aria-sort={
                    k === sort.key
                      ? sort.dir === 1
                        ? "ascending"
                        : "descending"
                      : undefined
                  }
                >
                  {k ? (
                    <button
                      type="button"
                      onClick={() =>
                        setSort({
                          key: k,
                          dir: sort.key === k && sort.dir === 1 ? -1 : 1,
                        })
                      }
                    >
                      {l} ↕
                    </button>
                  ) : (
                    l
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.sku} className="border-t border-line hover:bg-tint">
                <td className="p-2 py-3">
                  <Link
                    className="font-semibold text-blue"
                    href={`/app/inventory/${p.sku}`}
                  >
                    {p.name}
                  </Link>
                </td>
                <td className="p-2">{p.sku}</td>
                <td className="p-2">{p.stock}</td>
                <td className="p-2">{p.cover}</td>
                <td className="p-2">
                  <Badge level={p.risk} />
                </td>
                <td className="p-2">{p.evidence}</td>
                <td className="p-2">{p.updated}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!rows.length && (
        <p className="py-6 text-center text-muted">
          No products match. Clear the search or filters.
        </p>
      )}
      <p className="mt-2 text-xs text-muted">
        Showing {rows.length} of {items.length} sample records.
      </p>
    </>
  );
}
