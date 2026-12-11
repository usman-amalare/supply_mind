import "@fontsource-variable/schibsted-grotesk";
import "@fontsource-variable/mulish";
import "@fontsource-variable/inter";
import "./globals.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "SupplyMind | Inventory Intelligence",
  description:
    "Understand stock-out risks, monitor suppliers and make better-informed inventory decisions.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  // suppressHydrationWarning: browser extensions (e.g. the focus-visible polyfill and
  // ColorZilla) inject attributes onto <html>/<body> before React hydrates, which React
  // reports as a hydration mismatch it cannot fix. The attributes are not ours.
  // data-scroll-behavior: Next.js needs the explicit opt-in when CSS sets
  // `scroll-behavior: smooth` on <html>, otherwise it warns on every navigation.
  return (
    <html lang="en" data-scroll-behavior="smooth" suppressHydrationWarning>
      <body className="font-sans antialiased" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
