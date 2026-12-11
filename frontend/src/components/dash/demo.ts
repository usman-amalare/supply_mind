/**
 * Illustrative dashboard demo data only.
 * Not live backend values. Replace later with OpenAPI-typed API client responses.
 */
import { products as base } from "@/components/marketing/data";

const extra = [
  ["RIC-50", "Grains", "82", "Moderate"],
  ["OIL-05", "Oils", "58", "Moderate"],
  ["TOM-CT", "Canned goods", "51", "Limited"],
  ["SUG-50", "Sweeteners", "18", "Strong"],
] as const;

export const items = base.map((p, i) => ({
  ...p,
  sku: extra[i][0],
  category: extra[i][1],
  score: Number(extra[i][2]),
  evidence: extra[i][3],
  updated: "10 Dec 2026",
}));

export type Item = (typeof items)[number];

export const alerts = [
  {
    id: "a1",
    type: "Stock-out risk",
    entity: "Parboiled rice, 50kg",
    severity: "High" as const,
    text: "Cover is below the supplier lead time.",
    date: "10 Dec",
  },
  {
    id: "a2",
    type: "Late delivery",
    entity: "Eko Foods Supply",
    severity: "Medium" as const,
    text: "Last delivery arrived 3 days late.",
    date: "8 Dec",
  },
];

export const suppliers = [
  { name: "Delta Grain Traders", lead: "14 days", record: "6 of 8 on time", late: "2 recent" },
  {
    name: "Eko Foods Supply",
    lead: "12 days",
    record: "5 of 6 on time",
    late: "3 days, last order",
  },
  {
    name: "Northern Sweet Co.",
    lead: "9 days",
    record: "Not enough history",
    late: "Unknown",
  },
];

export const weeks = [
  [60, 44],
  [35, 52],
  [80, 49],
  [20, 58],
  [55, 47],
  [40, 61],
  [90, 55],
  [80, 53],
];
