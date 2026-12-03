'use client';

import { motion, useScroll } from 'framer-motion';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import AnimatedCounter from './AnimatedCounter';

const LINKS = [
  { href: '/#taxonomy', label: 'Threats' },
  { href: '/#demo', label: 'Scan a PDF' },
  { href: '/#rank', label: 'Ranking' },
  { href: '/#benchmark', label: 'Benchmark' },
  { href: '/#architecture', label: 'How it works' },
];

const SECTION_IDS = LINKS.map((l) => l.href.split('#')[1]);

export default function Navbar({ threatsCaught = 0 }: { threatsCaught?: number }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const { scrollYProgress } = useScroll();

  // Highlight the section crossing the middle of the viewport, so the nav
  // always says where the reader is instead of looking like five dead links.
  useEffect(() => {
    const sections = SECTION_IDS.map((id) => document.getElementById(id)).filter(
      (el): el is HTMLElement => el !== null,
    );
    if (!sections.length) return;
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible) setActive(visible.target.id);
        else if (window.scrollY < 200) setActive(null);
      },
      { rootMargin: '-45% 0px -50% 0px', threshold: [0, 0.25, 0.75] },
    );
    sections.forEach((s) => observer.observe(s));
    return () => observer.disconnect();
  }, []);

  // Escape closes the mobile sheet, as a menu button should.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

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
          {LINKS.map((l) => {
            const id = l.href.split('#')[1];
            const isActive = active === id;
            return (
              <Link
                key={l.href}
                href={l.href}
                aria-current={isActive ? 'location' : undefined}
                className={`relative py-1 transition-colors hover:text-ink ${isActive ? 'text-ink' : ''}`}
              >
                {l.label}
                <span
                  aria-hidden
                  className={`absolute inset-x-0 -bottom-0.5 h-0.5 rounded-full bg-gate transition-opacity ${
                    isActive ? 'opacity-100' : 'opacity-0'
                  }`}
                />
              </Link>
            );
          })}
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

      {/* Reading progress: how far through the argument the reader is. */}
      <motion.div
        aria-hidden
        style={{ scaleX: scrollYProgress }}
        className="h-0.5 origin-left bg-gate"
      />

      {open && (
        <nav id="mobile-menu" className="border-t border-rule bg-desk px-6 pb-4 md:hidden" aria-label="Sections">
          <ul className="divide-y divide-rule">
            {[...LINKS, { href: '/dashboard', label: 'Dashboard' }].map((l) => (
              <li key={l.href}>
                <Link
                  href={l.href}
                  aria-current={active === l.href.split('#')[1] ? 'location' : undefined}
                  className="flex items-center justify-between py-3 text-base font-medium"
                  onClick={() => setOpen(false)}
                >
                  {l.label}
                  {active === l.href.split('#')[1] && (
                    <span className="rounded-full bg-gate-wash px-2 py-0.5 text-[11px] font-medium text-gate">
                      here
                    </span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </header>
  );
}
