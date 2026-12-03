'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import BenchmarkSection from '@/components/BenchmarkSection';
import Footer from '@/components/Footer';
import Navbar from '@/components/Navbar';
import { getBenchmarkStatus, runBenchmark } from '@/lib/api';
import type { BenchmarkStatus } from '@/lib/types';

export default function DashboardPage() {
  const [token, setToken] = useState('');
  const [status, setStatus] = useState<BenchmarkStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);

  // Resume the view if a run is already in progress (e.g. after a reload).
  useEffect(() => {
    getBenchmarkStatus()
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);

  // Poll only while running; stop as soon as it settles.
  useEffect(() => {
    if (status?.status !== 'running') return;
    const id = setInterval(() => {
      getBenchmarkStatus()
        .then(setStatus)
        .catch((e) => setError(e instanceof Error ? e.message : 'Status unavailable'));
    }, 2000);
    return () => clearInterval(id);
  }, [status?.status]);

  const start = async () => {
    setStarting(true);
    setError(null);
    try {
      setStatus(await runBenchmark(token.trim() || undefined));
    } catch (e) {
      // A 403 here means the server wants an admin token (or a loopback caller).
      setError(e instanceof Error ? e.message : 'Could not start the benchmark');
    } finally {
      setStarting(false);
    }
  };

  const running = status?.status === 'running';
  const percent =
    status && status.total > 0 ? Math.round((status.progress / status.total) * 100) : 0;

  return (
    <>
      <Navbar />
      <main className="mx-auto max-w-6xl px-6 pt-28">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-4xl font-bold tracking-tight">Benchmark runner</h1>
            <p className="mt-2 max-w-xl text-graphite">
              The paid run scores every attack against its own clean twin, so a strong candidate is
              never mistaken for a successful attack. It costs tokens: roughly two model calls per
              resume.
            </p>
          </div>
          <div className="flex items-end gap-2">
            <label className="text-xs text-graphite">
              Admin token (only if the API sets one)
              <input
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="mt-1 block w-48 rounded-lg border border-rule bg-sheet px-3 py-2 font-mono text-xs"
                placeholder="X-TrustGate-Token"
                autoComplete="off"
              />
            </label>
            <button className="btn-primary" onClick={start} disabled={starting || running}>
              {running ? `Running… ${percent}%` : starting ? 'Starting…' : 'Run benchmark live'}
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-6 rounded-lg bg-flag-wash px-3 py-2 font-mono text-xs text-flag" role="alert">
            {error}
          </div>
        )}

        {status && status.status !== 'idle' && (
          <div className="panel mt-6 p-5" role="status" aria-live="polite">
            <div className="h-2 overflow-hidden rounded-full bg-desk">
              <div
                className="h-full rounded-full bg-gate transition-all"
                style={{ width: `${status.status === 'done' ? 100 : Math.max(3, percent)}%` }}
              />
            </div>
            <p className="mt-3 text-sm text-graphite">
              {status.status === 'running' && (
                <>
                  {status.total > 0
                    ? `Scored ${status.progress}/${status.total} resumes.`
                    : 'Starting: building the 40-resume set.'}{' '}
                  Leave this tab open; the run continues on the server.
                </>
              )}
              {status.status === 'done' && (
                <>
                  Finished. {status.message}{' '}
                  <Link href="/#benchmark" className="font-medium text-gate hover:underline">
                    View the results
                  </Link>
                  .
                </>
              )}
              {status.status === 'error' && <>Failed: {status.error}</>}
            </p>
          </div>
        )}

        <BenchmarkSection embedded />
      </main>
      <div className="mt-12">
        <Footer />
      </div>
    </>
  );
}
