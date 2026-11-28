'use client';

import { useState } from 'react';
import BenchmarkSection from '@/components/BenchmarkSection';
import Footer from '@/components/Footer';
import Navbar from '@/components/Navbar';

export default function DashboardPage() {
  const [progress, setProgress] = useState(0);
  const [running, setRunning] = useState(false);

  const runLive = async () => {
    setRunning(true);
    setProgress(0);
    // Progress animation while the 40-resume benchmark runs (LLM-bound).
    const timer = setInterval(() => setProgress((p) => Math.min(95, p + 100 / 80)), 500);
    try {
      await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'}/benchmark?force=true`);
    } finally {
      clearInterval(timer);
      setProgress(100);
      setRunning(false);
      window.location.reload();
    }
  };

  return (
    <>
      <Navbar />
      <main className="mx-auto max-w-6xl px-6 pt-28">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-4xl font-bold tracking-tight">Benchmark runner</h1>
            <p className="mt-2 text-graphite">Run the full benchmark against the configured LLM and compare both modes.</p>
          </div>
          <button className="btn-primary" onClick={runLive} disabled={running}>
            {running ? `Running… ${Math.round(progress)}%` : 'Run benchmark live'}
          </button>
        </div>

        {running && (
          <div className="panel mt-6 p-5" role="status">
            <div className="h-2 overflow-hidden rounded-full bg-desk">
              <div className="h-full rounded-full bg-gate transition-all" style={{ width: `${progress}%` }} />
            </div>
            <p className="mt-3 text-sm text-graphite">
              Scoring 40 resumes in 2 pipeline modes. Each pair makes about 2 LLM calls, so expect several
              minutes depending on rate limits.
            </p>
          </div>
        )}
        <div className="-mx-6">
          <BenchmarkSection />
        </div>
      </main>
      <div className="mt-12">
        <Footer />
      </div>
    </>
  );
}
