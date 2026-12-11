export type Product = {
  name: string;
  stock: number;
  cover: number;
  lead: number;
  risk: "High" | "Medium" | "Low";
};

/** Illustrative demo data for the landing preview only — not live backend values. */
export const products: Product[] = [
  { name: "Parboiled rice, 50kg", stock: 42, cover: 6, lead: 14, risk: "High" },
  { name: "Vegetable oil, 5L", stock: 118, cover: 11, lead: 12, risk: "Medium" },
  { name: "Tomato paste, carton", stock: 96, cover: 13, lead: 10, risk: "Medium" },
  { name: "Granulated sugar, 50kg", stock: 210, cover: 29, lead: 9, risk: "Low" },
];

export const tone = {
  High: "bg-red-50 text-red-700",
  Medium: "bg-amber-50 text-amber-800",
  Low: "bg-emerald-50 text-emerald-800",
} as const;
