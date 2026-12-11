import {
  Boxes,
  TriangleAlert,
  Truck,
  ChartLine,
  CloudSun,
  MessageSquareText,
  BellRing,
} from "lucide-react";
import type { ReactNode } from "react";
import { CoverBar } from "./Dashboard";

const rows = (entries: string[][]) => (
  <dl className="text-sm">
    {entries.map(([a, b]) => (
      <div key={a} className="flex justify-between gap-3 border-t border-line py-2">
        <dt>{a}</dt>
        <dd className="font-semibold">{b}</dd>
      </div>
    ))}
  </dl>
);

const features: {
  title: string;
  text: string;
  icon: typeof Boxes;
  span: string;
  visual: ReactNode;
}[] = [
  {
    title: "Inventory intelligence",
    text: "Understand stock positions and how inventory moves.",
    icon: Boxes,
    span: "md:col-span-4",
    visual: rows([
      ["Received this week", "+80 units"],
      ["Sold this week", "−53 units"],
      ["Adjustments", "−2 units"],
    ]),
  },
  {
    title: "Stock-out risk",
    text: "Find products that may run out before replenishment.",
    icon: TriangleAlert,
    span: "md:col-span-2",
    visual: (
      <>
        <CoverBar cover={6} lead={14} />
        <p className="mt-3 text-sm">6 days of cover, 14 day lead time</p>
      </>
    ),
  },
  {
    title: "Supplier intelligence",
    text: "See lead-time patterns and delivery reliability.",
    icon: Truck,
    span: "md:col-span-2",
    visual: rows([
      ["Typical lead time", "12 days"],
      ["Recent late deliveries", "2 of 8"],
    ]),
  },
  {
    title: "Demand signals",
    text: "Estimate demand from the sales history you have.",
    icon: ChartLine,
    span: "md:col-span-4",
    visual: (
      <div aria-hidden className="flex h-24 items-end gap-2">
        {[40, 52, 47, 61, 55, 70, 66, 78, 72, 85].map((h, i) => (
          <span
            key={i}
            className="flex-1 rounded-t bg-blue"
            style={{ height: `${h}%`, opacity: 0.35 + i * 0.07 }}
          />
        ))}
      </div>
    ),
  },
  {
    title: "Seasonality and FX",
    text: "Keep relevant outside factors in view.",
    icon: CloudSun,
    span: "md:col-span-2",
    visual: rows([
      ["Festive season", "Approaching"],
      ["NGN exchange rate", "Watch"],
    ]),
  },
  {
    title: "Explainable insights",
    text: "Know why a product was flagged and what may help.",
    icon: MessageSquareText,
    span: "md:col-span-2",
    visual: (
      <p className="rounded-lg bg-tint p-3 text-sm">
        Stock may run out before a new order arrives. Consider confirming supplier
        availability.
      </p>
    ),
  },
  {
    title: "Alerts and priorities",
    text: "Put the most urgent inventory first.",
    icon: BellRing,
    span: "md:col-span-2",
    visual: rows([
      ["Rice, 50kg", "High"],
      ["Vegetable oil, 5L", "Medium"],
    ]),
  },
];

export function Features() {
  return (
    <section id="product" className="wrap py-24">
      <h2 className="h2 max-w-xl">One view of what you hold and what could go wrong</h2>
      <div className="mt-10 grid gap-4 md:grid-cols-6">
        {features.map(({ title, text, icon: Icon, span, visual }) => (
          <article
            key={title}
            className={`card flex flex-col justify-between gap-6 transition-colors hover:border-blue ${span}`}
          >
            <div>
              <Icon className="mb-4 text-blue" aria-hidden />
              <h3 className="text-lg font-bold">{title}</h3>
              <p className="mt-1 text-muted">{text}</p>
            </div>
            {visual}
          </article>
        ))}
      </div>
    </section>
  );
}
