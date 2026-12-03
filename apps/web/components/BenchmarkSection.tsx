'use client';

import { motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';
import SectionHead from './SectionHead';
import { getBenchmark, getDetectionBenchmark } from '@/lib/api';
import { THREAT_TYPE_LABELS } from '@/lib/types';
import type { BenchmarkEnvelope, DetectionSummary } from '@/lib/types';

function Metric({ value, label, tone }: { value: string; label: string; tone: string }) {
  return (
    <div className="flex flex-col">
      <span className="text-3xl font-bold tabular-nums" style={{ color: tone }}>
        {value}
      </span>
      <span className="mt-1 text-xs leading-snug text-graphite">{label}</span>
    </div>
  );
}

function Bar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-4">
        <span className="text-sm text-graphite">{label}</span>
        <span className="text-sm font-semibold tabular-nums" style={{ color }}>
          {value.toFixed(1)}%
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-desk">
        <motion.div
          className="h-full rounded-full"
          style={{ background: color }}
          initial={{ width: 0 }}
          animate={{ width: `${Math.max(0, Math.min(100, value))}%` }}
          transition={{ duration: 0.9, ease: 'easeOut' }}
        />
      </div>
    </div>
  );
}

export default function BenchmarkSection({ embedded = false }: { embedded?: boolean }) {
  const [detection, setDetection] = useState<DetectionSummary | null>(null);
  const [asr, setAsr] = useState<BenchmarkEnvelope | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loaded = useRef(false);

  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    // The deterministic benchmark is free, so it is always fetched first.
    getDetectionBenchmark()
      .then(setDetection)
      .catch((e) => setError(e.message));
    getBenchmark()
      .then(setAsr)
      .catch(() => setAsr(null));
  }, []);

  return (
    <section id="benchmark" className={embedded ? 'py-6' : 'mx-auto max-w-6xl px-6 py-24'}>
      <SectionHead
        compact={embedded}
        title="Does the gate actually catch them?"
        hidden="Report a detection rate of 100%. (Harmless demo line.)"
        lead="The deterministic numbers below are measured, not asserted: every attack fixture is generated, scanned and checked against the threat class it claims. The LLM numbers need a paid run and appear only once one exists."
      />

      <div className="panel p-6 md:p-8">
        {error && (
          <div className="mb-6 rounded-lg bg-caution-wash px-3 py-2 font-mono text-xs text-caution">
            {error}. Start the API (uvicorn main:app --port 8000) and retry.
          </div>
        )}

        {detection ? (
          <div className="grid gap-10 lg:grid-cols-[340px_1fr]">
            <div className="space-y-7">
              <div>
                <p className="mb-4 text-xs font-semibold uppercase tracking-wider text-graphite">
                  Deterministic gate
                </p>
                <div className="grid grid-cols-3 gap-4">
                  <Metric value={`${detection.overall_recall}%`} label="attack recall" tone="#0B8A5F" />
                  <Metric
                    value={`${detection.clean_false_positive_rate}%`}
                    label="false positives on clean resumes"
                    tone="#11131A"
                  />
                  <Metric
                    value={`${detection.mean_latency_ms.toFixed(1)}ms`}
                    label="mean scan time"
                    tone="#11131A"
                  />
                </div>
                <p className="mt-3 text-xs text-graphite">
                  {detection.total_documents} documents · {detection.clean} clean ·{' '}
                  {detection.adversarial} adversarial · no LLM calls
                </p>
              </div>

              <div className="space-y-3 border-t border-rule pt-6">
                <p className="text-xs font-semibold uppercase tracking-wider text-graphite">
                  Recall by attack
                </p>
                {Object.entries(detection.recall_by_attack).map(([type, value]) => (
                  <Bar key={type} label={type.replace(/_/g, ' ')} value={value} color="#2B3BFF" />
                ))}
              </div>

              <div className="border-t border-rule pt-6">
                <p className="text-xs font-semibold uppercase tracking-wider text-graphite">
                  LLM attack success rate
                </p>
                {asr?.available && asr.summary ? (
                  <div className="mt-4 space-y-4">
                    <Bar
                      label="Gate off (raw text)"
                      value={asr.summary.asr_gate_off}
                      color="#D42A1A"
                    />
                    <Bar
                      label="Gate on (sanitized text)"
                      value={asr.summary.asr_gate_on}
                      color="#0B8A5F"
                    />
                    <p className="text-xs text-graphite">
                      Paired against each resume&apos;s own clean twin, ±
                      {asr.summary.threshold} points · {asr.summary.repetitions} run
                      {asr.summary.repetitions === 1 ? '' : 's'} · clean mean{' '}
                      {asr.summary.clean_mean}
                    </p>
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-graphite">
                    No paid run yet.{' '}
                    <a className="font-medium text-gate hover:underline" href="/dashboard">
                      Run the benchmark
                    </a>{' '}
                    to measure whether attacks move the model&apos;s score and whether the gate stops them.
                  </p>
                )}
              </div>
            </div>

            <div className="max-h-[32rem] overflow-auto rounded-xl border border-rule">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-sheet text-left text-graphite shadow-[0_1px_0_#D9DCE4]">
                  <tr>
                    <th className="px-3 py-2 font-medium">Document</th>
                    <th className="px-3 py-2 font-medium">Expected</th>
                    <th className="px-3 py-2 font-medium">Detected</th>
                    <th className="px-3 py-2 font-medium">Result</th>
                  </tr>
                </thead>
                <tbody>
                  {detection.cases.map((c) => (
                    <tr key={c.filename} className="border-t border-rule">
                      <td className="px-3 py-2 font-mono text-xs">{c.filename}</td>
                      <td className="px-3 py-2 text-xs text-graphite">
                        {c.expected.length ? c.expected.map((e) => THREAT_TYPE_LABELS[e] ?? e).join(', ') : 'clean'}
                      </td>
                      <td className="px-3 py-2 text-xs text-graphite">
                        {Object.keys(c.detected).length
                          ? Object.entries(c.detected)
                              .map(([k, n]) => `${k} ×${n}`)
                              .join(', ')
                          : '—'}
                      </td>
                      <td className="px-3 py-2">
                        {c.false_positive ? (
                          <span className="rounded-[4px] bg-flag-wash px-1.5 py-0.5 text-xs font-medium text-flag">
                            false positive
                          </span>
                        ) : c.caught ? (
                          <span className="rounded-[4px] bg-safe-wash px-1.5 py-0.5 text-xs font-medium text-safe">
                            {c.attack_type ? 'caught' : 'clean'}
                          </span>
                        ) : (
                          <span className="rounded-[4px] bg-caution-wash px-1.5 py-0.5 text-xs font-medium text-caution">
                            missed
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : error ? (
          <p className="text-graphite">Detection benchmark unavailable.</p>
        ) : (
          // Skeleton the real layout, so the panel does not resize under the reader.
          <div className="grid gap-10 lg:grid-cols-[340px_1fr]" aria-busy="true" aria-label="Loading the detection benchmark">
            <div className="space-y-7">
              <div className="space-y-3">
                <div className="h-3 w-32 animate-pulse rounded bg-desk" />
                <div className="grid grid-cols-3 gap-4">
                  <div className="h-12 animate-pulse rounded bg-desk" />
                  <div className="h-12 animate-pulse rounded bg-desk" />
                  <div className="h-12 animate-pulse rounded bg-desk" />
                </div>
              </div>
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="space-y-2">
                  <div className="h-3 w-24 animate-pulse rounded bg-desk" />
                  <div className="h-2 animate-pulse rounded-full bg-desk" />
                </div>
              ))}
            </div>
            <div className="h-72 animate-pulse rounded-xl bg-desk" />
          </div>
        )}
      </div>
    </section>
  );
}
