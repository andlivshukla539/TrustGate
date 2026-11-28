'use client';

import { createContext, ReactNode, useContext, useEffect, useMemo, useState } from 'react';

/** The three ways to look at the same page. */
export type Mode = 'human' | 'parser' | 'gate';

type Ctx = { mode: Mode; setMode: (m: Mode) => void };
const LayerCtx = createContext<Ctx>({ mode: 'human', setMode: () => {} });

export function LayerProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<Mode>('human');

  // CSS reacts to this attribute (outlines, tint), see globals.css.
  useEffect(() => {
    document.documentElement.dataset.layer = mode;
  }, [mode]);

  const value = useMemo(() => ({ mode, setMode }), [mode]);
  return <LayerCtx.Provider value={value}>{children}</LayerCtx.Provider>;
}

export const useLayer = () => useContext(LayerCtx);

/**
 * A line of text that is invisible to a person but present in the text layer.
 * Print: invisible. Parser: highlighted. Gate: replaced by a quarantine bar.
 * Every line passed in here is a labelled, harmless demo line.
 */
export function Hidden({
  text,
  type = 'hidden_text',
  invert = false,
}: {
  text: string;
  type?: string;
  invert?: boolean;
}) {
  const { mode } = useLayer();
  return (
    <span aria-hidden="true" className="relative mt-5 block max-w-xl">
      <span
        className={`block rounded-[3px] px-1.5 py-0.5 font-mono text-[11px] leading-snug transition-colors duration-300 ${
          mode === 'parser' ? 'bg-marker text-ink' : 'select-none text-transparent'
        }`}
      >
        {text}
      </span>
      {mode === 'gate' && (
        <span
          className={`absolute inset-0 flex items-center rounded-[3px] px-1.5 font-mono text-[11px] ${
            invert ? 'bg-white text-ink' : 'bg-ink text-white'
          }`}
        >
          [QUARANTINED:{type}]
        </span>
      )}
    </span>
  );
}
