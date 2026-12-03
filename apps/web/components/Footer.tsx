'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { getHealth } from '@/lib/api';

/** Live gate status, so the footer says whether the scanned numbers are reachable. */
export default function Footer() {
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then(() => {
        if (!cancelled) setOnline(true);
      })
      .catch(() => {
        if (!cancelled) setOnline(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <footer className="bg-ink text-white/60">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 border-t border-white/10 px-6 pb-24 pt-10 text-sm sm:flex-row sm:items-center sm:justify-between">
        <p>TrustGate checks every resume with fixed rules before any model reads it.</p>
        <div className="flex flex-wrap items-center gap-5">
          <span className="inline-flex items-center gap-2 font-mono text-xs" aria-live="polite">
            <span
              aria-hidden
              className={`h-2 w-2 rounded-full ${
                online === null ? 'bg-white/30' : online ? 'bg-safe' : 'bg-flag'
              }`}
            />
            {online === null ? 'checking the API' : online ? 'gate online' : 'API offline'}
          </span>
          <Link href="/dashboard" className="font-medium text-white hover:text-marker">
            Open the benchmark dashboard
          </Link>
        </div>
      </div>
    </footer>
  );
}
