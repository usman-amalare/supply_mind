import { Bell, Boxes, LayoutGrid, Truck, Search } from "lucide-react";
import { products, tone } from "./data";

export function CoverBar({ cover, lead }: { cover: number; lead: number }) {
  return (
    <div
      className="relative h-2 w-full rounded bg-slate-100"
      role="img"
      aria-label={`${cover} days of cover, ${lead} day lead time`}
    >
      <div
        className={`h-2 rounded ${cover < lead ? "bg-red-500" : "bg-blue"}`}
        style={{ width: `${(cover / 30) * 100}%` }}
      />
      <span
        className="absolute -top-1 h-4 w-0.5 bg-ink"
        style={{ left: `${(lead / 30) * 100}%` }}
      />
    </div>
  );
}

export function Dashboard() {
  const nav = [
    [LayoutGrid, "Overview"],
    [Boxes, "Inventory"],
    [Truck, "Suppliers"],
    [Bell, "Alerts"],
  ] as const;
  return (
    <figure className="mt-12">
      <div className="flex overflow-hidden rounded-2xl border border-line bg-white text-left text-sm shadow-2xl shadow-navy/10">
        <div aria-hidden className="hidden w-44 shrink-0 bg-navy p-4 text-blue-100 lg:block">
          <p className="mb-6 font-bold text-white">SupplyMind</p>
          {nav.map(([Icon, label], i) => (
            <p
              key={label}
              className={`mb-1 flex gap-2 rounded-lg p-2 ${i === 0 ? "bg-white/10 text-white" : ""}`}
            >
              <Icon size={18} />
              {label}
            </p>
          ))}
        </div>
        <div className="min-w-0 flex-1 bg-page">
          <div className="flex justify-between border-b border-line bg-white px-4 py-3">
            <b>Inventory overview</b>
            <span aria-hidden className="flex items-center gap-2 text-muted">
              <Search size={16} />
              Demo store
            </span>
          </div>
          <div className="grid gap-3 p-4 md:grid-cols-3">
            {(
              [
                ["Products tracked", "64"],
                ["Need attention", "3"],
                ["Open alerts", "2"],
              ] as const
            ).map(([label, value]) => (
              <div key={label} className="card !p-4">
                <p className="text-muted">{label}</p>
                <p className="text-2xl font-bold">{value}</p>
              </div>
            ))}
            <div className="card !p-4 md:col-span-2">
              <p className="font-semibold">Cover against supplier lead time</p>
              <p className="mb-2 text-xs text-muted">
                Bar: days of cover. Marker: lead time. Scale: 30 days.
              </p>
              <table className="w-full">
                <thead className="sr-only">
                  <tr>
                    <th>Product</th>
                    <th>Cover</th>
                    <th>Risk</th>
                  </tr>
                </thead>
                <tbody>
                  {products.map((p) => (
                    <tr key={p.name} className="border-t border-line">
                      <td className="py-3 pr-3">{p.name}</td>
                      <td className="hidden w-2/5 pr-3 sm:table-cell">
                        <CoverBar {...p} />
                      </td>
                      <td className="text-right">
                        <span
                          className={`rounded-full px-2 py-1 text-xs font-semibold ${tone[p.risk]}`}
                        >
                          {p.risk}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="space-y-3">
              <div className="card !p-4">
                <p className="font-semibold">Risk distribution</p>
                <div className="my-3 flex h-3 overflow-hidden rounded">
                  <span className="w-[2%] grow bg-red-500" />
                  <span className="w-[3%] grow-[2] bg-amber-400" />
                  <span className="grow-[61] bg-blue" />
                </div>
                <p className="text-xs text-muted">1 high, 2 medium, 61 low</p>
              </div>
              <div className="card !p-4">
                <p className="font-semibold">Recent alerts</p>
                <p className="mt-2">Rice cover is below lead time.</p>
                <p className="mt-2 text-muted">
                  Oil supplier&apos;s last delivery arrived 3 days late.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-xs text-muted">
        Illustrative demo data. Not connected to a live system.
      </figcaption>
    </figure>
  );
}
