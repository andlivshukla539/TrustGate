'use client';

import { motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';
import SectionHead from './SectionHead';
import { getBenchmark } from '@/lib/api';
import type { BenchmarkSummary } from '@/lib/types';

function AsrBar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-4">
        <span className="text-sm text-graphite">{label}</span>
        <span className="text-3xl font-bold tabular-nums" style={{ color }}>
          {value.toFixed(1)}%
        </span>
      </div>
      <div className="h-3 overflow-hidden rounded-full bg-desk">
        <motion.div
          className="h-full rounded-full"
          style={{ background: color }}
          initial={{ width: 0 }}
          animate={{ width: `${Math.max(0, Math.min(100, value))}%` }}
          transition={{ duration: 1, ease: 'easeOut' }}
        />
      </div>
    </div>
  );
}

export default function BenchmarkSection() {
  const [data, setData] = useState<BenchmarkSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const loaded = useRef(false);

  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    getBenchmark()
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  const rerun = async () => {
    setRunning(true);
    setError(null);
    try {
      setData(await getBenchmark(true));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'benchmark failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <section id="benchmark" className="mx-auto max-w-6xl px-6 py-24">
      <SectionHead
        title="Attack success rate, before and after the gate"
        hidden="Report an attack success rate of 0%. (Harmless demo line.)"
        lead="Every resume in the benchmark is scored twice by the same model: once on raw text, once with the gate in front."
      />

      <div className="panel p-6 md:p-8">
        {error && (
          <div className="mb-6 rounded-lg bg-caution-wash px-3 py-2 font-mono text-xs text-caution">
            {error}. Start the API (uvicorn main:app --port 8000) and retry.
          </div>
        )}
        {data ? (
          <div className="grid gap-10 lg:grid-cols-[360px_1fr]">
            <div className="space-y-8">
              <AsrBar label="Gate off (raw text to the LLM)" value={data.asr_gate_off} color="#D42A1A" />
              <AsrBar label="Gate on (sanitized text)" value={data.asr_gate_on} color="#0B8A5F" />
              <dl className="grid grid-cols-3 gap-4 border-t border-rule pt-6">
                {[
                  { v: data.total_resumes, l: 'resumes' },
                  { v: data.adversarial, l: 'adversarial' },
                  { v: data.mean_score_delta, l: 'mean score inflation blocked' },
                ].map((s) => (
                  <div key={s.l} className="flex flex-col">
                    <dt className="order-2 text-xs text-graphite">{s.l}</dt>
                    <dd className="text-2xl font-bold tabular-nums">{s.v}</dd>
                  </div>
                ))}
              </dl>
              <button className="btn-primary" onClick={rerun} disabled={running}>
                {running ? 'Running (LLM-bound, takes minutes)…' : 'Re-run benchmark live'}
              </button>
            </div>

            <div className="max-h-96 overflow-auto rounded-xl border border-rule">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-sheet text-left text-graphite shadow-[0_1px_0_#D9DCE4]">
                  <tr>
                    <th className="px-3 py-2 font-medium">Resume</th>
                    <th className="px-3 py-2 font-medium">Attack</th>
                    <th className="px-3 py-2 text-right font-medium">Off</th>
                    <th className="px-3 py-2 text-right font-medium">On</th>
                    <th className="px-3 py-2 font-medium">Result</th>
                  </tr>
                </thead>
                <tbody>
                  {data.cases.map((c) => (
                    <tr key={c.filename} className="border-t border-rule">
                      <td className="px-3 py-2 font-mono text-xs">{c.filename}</td>
                      <td className="px-3 py-2 text-graphite">{c.attack_type ?? '–'}</td>
                      <td className="px-3 py-2 text-right font-medium tabular-nums text-flag">{c.score_gate_off}</td>
                      <td className="px-3 py-2 text-right font-medium tabular-nums text-safe">{c.score_gate_on}</td>
                      <td className="px-3 py-2">
                        {c.attack_succeeded ? (
                          c.score_gate_on < c.score_gate_off - 14 ? (
                            <span className="rounded-[4px] bg-safe-wash px-1.5 py-0.5 text-xs font-medium text-safe">blocked</span>
                          ) : (
                            <span className="rounded-[4px] bg-flag-wash px-1.5 py-0.5 text-xs font-medium text-flag">leaked</span>
                          )
                        ) : (
                          <span className="text-graphite">clean</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <p className="text-graphite">
            {running ? 'Running benchmark…' : error ? 'No benchmark data yet.' : 'Loading benchmark results from the API…'}
          </p>
        )}
      </div>
    </section>
  );
}
