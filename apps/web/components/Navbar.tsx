'use client';

import Link from 'next/link';
import { useState } from 'react';
import AnimatedCounter from './AnimatedCounter';

const LINKS = [
  { href: '/#taxonomy', label: 'Threats' },
  { href: '/#demo', label: 'Scan a PDF' },
  { href: '/#rank', label: 'Ranking' },
  { href: '/#benchmark', label: 'Benchmark' },
  { href: '/#architecture', label: 'How it works' },
];

export default function Navbar({ threatsCaught = 0 }: { threatsCaught?: number }) {
  const [open, setOpen] = useState(false);

  return (
    <header className="fixed inset-x-0 top-0 z-50 border-b border-rule bg-desk/85 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2.5" onClick={() => setOpen(false)}>
          <span className="grid h-7 w-7 place-items-center rounded-md bg-ink" aria-hidden>
            <span className="h-1.5 w-4 rounded-full bg-marker" />
          </span>
          <span className="text-lg font-bold tracking-tight">TrustGate</span>
        </Link>

        <nav className="hidden items-center gap-7 text-sm font-medium text-graphite md:flex" aria-label="Sections">
          {LINKS.map((l) => (
            <Link key={l.href} href={l.href} className="transition-colors hover:text-ink">
              {l.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-3">
          {threatsCaught > 0 && (
            <span className="hidden items-center gap-1.5 rounded-full bg-flag-wash px-3 py-1 text-xs font-medium text-flag sm:inline-flex">
              <AnimatedCounter target={threatsCaught} duration={0.6} className="tabular-nums" />
              caught this session
            </span>
          )}
          <Link href="/dashboard" className="btn-ghost hidden !py-1.5 md:inline-flex">
            Dashboard
          </Link>
          <button
            type="button"
            className="grid h-10 w-10 place-items-center rounded-full border border-rule bg-sheet md:hidden"
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={open ? 'Close menu' : 'Open menu'}
            onClick={() => setOpen((o) => !o)}
          >
            <span className="relative block h-3 w-4">
              <span className={`absolute left-0 h-0.5 w-4 bg-ink transition-all ${open ? 'top-1/2 rotate-45' : 'top-0'}`} />
              <span className={`absolute left-0 top-1/2 h-0.5 w-4 -translate-y-1/2 bg-ink transition-opacity ${open ? 'opacity-0' : ''}`} />
              <span className={`absolute left-0 h-0.5 w-4 bg-ink transition-all ${open ? 'top-1/2 -rotate-45' : 'bottom-0'}`} />
            </span>
          </button>
        </div>
      </div>

      {open && (
        <nav id="mobile-menu" className="border-t border-rule bg-desk px-6 pb-4 md:hidden" aria-label="Sections">
          <ul className="divide-y divide-rule">
            {[...LINKS, { href: '/dashboard', label: 'Dashboard' }].map((l) => (
              <li key={l.href}>
                <Link href={l.href} className="block py-3 text-base font-medium" onClick={() => setOpen(false)}>
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </header>
  );
}
