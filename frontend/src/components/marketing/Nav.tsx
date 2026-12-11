"use client";

import Link from "next/link";
import { useState } from "react";
import { Menu, X } from "lucide-react";

const links = [
  ["Product", "#product"],
  ["Solutions", "#solutions"],
  ["How it works", "#how"],
  ["About", "#about"],
] as const;

export function Logo({ href = "#top" }: { href?: string }) {
  return (
    <a href={href} className="flex items-center gap-2 text-lg font-bold tracking-tight">
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden>
        <rect width="28" height="28" rx="7" fill="#2563EB" />
        <path d="M7 19h4v-5H7zm6 0h4V9h-4zm6 0h2v-8h-2z" fill="#fff" />
      </svg>
      SupplyMind
    </a>
  );
}

export function Nav() {
  const [open, setOpen] = useState(false);
  const items = (
    <>
      {links.map(([label, href]) => (
        <a
          key={href}
          href={href}
          onClick={() => setOpen(false)}
          className="py-2 text-muted hover:text-ink"
        >
          {label}
        </a>
      ))}
      <Link href="/sign-in" className="py-2 font-semibold" onClick={() => setOpen(false)}>
        Sign in
      </Link>
      <Link
        href="/sign-up"
        onClick={() => setOpen(false)}
        className="btn !py-2 text-center"
      >
        Get Started
      </Link>
    </>
  );
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-white">
      <nav aria-label="Main" className="wrap flex h-16 items-center justify-between">
        <Logo />
        <div className="hidden items-center gap-7 text-sm md:flex">{items}</div>
        <button
          className="p-2 md:hidden"
          aria-expanded={open}
          aria-controls="menu"
          aria-label="Toggle menu"
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
      </nav>
      {open && <div id="menu" className="wrap flex flex-col pb-4 md:hidden">{items}</div>}
    </header>
  );
}
