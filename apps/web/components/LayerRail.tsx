'use client';

import { useEffect, useState } from 'react';
import { Mode, useLayer } from '@/lib/layer';

const OPTIONS: { id: Mode; label: string; hint: string }[] = [
  { id: 'human', label: 'Print', hint: 'What a person sees' },
  { id: 'parser', label: 'Parser', hint: 'What a parser extracts' },
  { id: 'gate', label: 'Gate', hint: 'After TrustGate' },
];

/** Switches the whole page between the three layers once the hero is behind you. */
export default function LayerRail() {
  const { mode, setMode } = useLayer();
  const [show, setShow] = useState(false);

  useEffect(() => {
    const on = () => {
      const hero = document.getElementById('hero');
      const end = hero ? hero.offsetHeight - window.innerHeight * 0.6 : 400;
      setShow(window.scrollY > end);
    };
    on();
    window.addEventListener('scroll', on, { passive: true });
    window.addEventListener('resize', on);
    return () => {
      window.removeEventListener('scroll', on);
      window.removeEventListener('resize', on);
    };
  }, []);

  if (!show) return null;

  return (
    <div
      role="radiogroup"
      aria-label="Page layer"
      className="fixed bottom-4 left-1/2 z-40 flex -translate-x-1/2 items-center gap-1 rounded-full border border-rule bg-sheet/95 p-1 shadow-sheet backdrop-blur sm:left-auto sm:right-6 sm:translate-x-0"
    >
      <span className="hidden pl-3 pr-1 text-xs text-graphite sm:inline">View page as</span>
      {OPTIONS.map((o) => (
        <button
          key={o.id}
          type="button"
          role="radio"
          aria-checked={mode === o.id}
          title={o.hint}
          onClick={() => setMode(o.id)}
          className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
            mode === o.id ? (o.id === 'gate' ? 'bg-gate text-white' : 'bg-ink text-white') : 'text-graphite hover:text-ink'
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
