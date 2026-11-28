'use client';

import { useMotionValueEvent, useScroll } from 'framer-motion';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { Component, ReactNode, useRef } from 'react';
import { Mode, useLayer } from '@/lib/layer';

const DocumentStack = dynamic(() => import('./three/DocumentStack'), { ssr: false });

/** If WebGL is unavailable the hero still reads fine without the 3D stack. */
class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

const STEPS: { id: Mode; label: string; caption: string }[] = [
  {
    id: 'human',
    label: 'Print',
    caption: 'This is what a recruiter sees: a clean, ordinary resume. Nothing looks wrong, so nobody looks twice.',
  },
  {
    id: 'parser',
    label: 'Text and metadata',
    caption:
      'Behind the print sit two more layers. The text layer and the metadata hold a hidden instruction, a zero-width character, look-alike letters and a poisoned Producer field.',
  },
  {
    id: 'gate',
    label: 'Gate',
    caption: 'The gate sweeps every layer and replaces each flagged span with a marker before any model reads the text.',
  },
];

export default function Hero() {
  const ref = useRef<HTMLElement>(null);
  const progress = useRef(0);
  const { mode, setMode } = useLayer();

  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });
  useMotionValueEvent(scrollYProgress, 'change', (v) => {
    progress.current = v;
    // Only drive the page's mode while the hero is actually being scrolled through.
    if (v > 0 && v < 0.995) setMode(v < 0.3 ? 'human' : v < 0.58 ? 'parser' : 'gate');
  });

  const step = STEPS.findIndex((s) => s.id === mode);

  return (
    <section id="hero" ref={ref} className="relative h-[320vh]">
      <div className="dots sticky top-0 h-screen overflow-hidden">
        <div className="pointer-events-none absolute inset-0" aria-hidden>
          <Boundary>
            <DocumentStack progress={progress} />
          </Boundary>
        </div>

        <div className="relative mx-auto flex h-full max-w-6xl flex-col justify-between gap-8 px-6 pb-8 pt-24">
          <div className="my-auto max-w-xl">
            <h1 className="text-balance text-[clamp(2.6rem,6.2vw,5.5rem)] font-bold leading-[0.96] tracking-tight">
              Your resume screener reads text no human can see
            </h1>
            <p className="mt-5 max-w-md text-lg text-graphite">
              Hidden PDF text can tell an LLM to rank a candidate first. TrustGate finds it and removes it before
              the model reads a word.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="#demo" className="btn-primary">
                Scan a resume
              </Link>
              <Link href="#benchmark" className="btn-ghost">
                See the benchmark
              </Link>
            </div>
          </div>

          <div className="max-w-md shrink-0">
            <ol className="mb-3 flex flex-wrap gap-1.5" aria-label="Scroll progress">
              {STEPS.map((s, i) => (
                <li
                  key={s.id}
                  aria-current={i === step ? 'step' : undefined}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                    i === step ? 'bg-ink text-white' : i < step ? 'bg-ink/10 text-ink' : 'text-graphite'
                  }`}
                >
                  {i + 1} {s.label}
                </li>
              ))}
            </ol>
            <p aria-live="polite" className="min-h-[4.5rem] text-sm text-graphite">
              {STEPS[Math.max(0, step)].caption}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
