import Link from "next/link";
import type { ReactNode } from "react";
import { tone } from "@/components/marketing/data";
import type { Item } from "./demo";

export const Panel = ({
  title,
  href,
  children,
  className = "",
}: {
  title: string;
  href?: string;
  children: ReactNode;
  className?: string;
}) => (
  <section className={`card !rounded-xl !p-5 min-w-0 ${className}`}>
    <div className="mb-3 flex justify-between gap-3">
      <h2 className="font-bold">{title}</h2>
      {href && (
        <Link href={href} className="text-sm font-semibold text-blue">
          View all
        </Link>
      )}
    </div>
    {children}
  </section>
);

export const Badge = ({ level }: { level: Item["risk"] }) => (
  <span className={`rounded-full px-2 py-1 text-xs font-semibold ${tone[level]}`}>{level}</span>
);

export function Distribution() {
  return (
    <>
      {(
        [
          ["High", 1],
          ["Medium", 2],
          ["Low", 61],
        ] as const
      ).map(([l, n]) => (
        <div key={l} className="mb-3 grid grid-cols-[4.5rem_1fr_2rem] items-center gap-2">
          <Badge level={l} />
          <span className="h-3 rounded bg-slate-100">
            <span
              className="block h-3 min-w-1 rounded bg-navy"
              style={{ width: `${(n / 61) * 100}%` }}
            />
          </span>
          <b className="text-right">{n}</b>
        </div>
      ))}
      <p className="text-xs text-muted">
        Products per backend risk band (demo). Results depend on the evidence available and are not
        guarantees.
      </p>
    </>
  );
}

export const Insight = () => (
  <section className="rounded-xl bg-navy p-5 text-white">
    <h2 className="font-bold">Why rice needs attention</h2>
    <p className="mt-2 text-blue-100">
      Available stock and recent demand signals indicate that replenishment should be reviewed.
    </p>
    <ul className="my-3 list-disc pl-5">
      <li>6 days of cover against a 14 day lead time</li>
      <li>Recent sales are higher</li>
    </ul>
    <p>
      <b>Evidence:</b> Moderate. <b>Next:</b> confirm availability with your supplier.
    </p>
    <Link href="/app/inventory/RIC-50" className="mt-3 inline-block underline">
      See the full explanation
    </Link>
    <p className="mt-3 text-xs text-blue-200">
      Illustrative AI explanation. The backend, not the AI, calculates risk.
    </p>
  </section>
);
