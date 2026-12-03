import Link from 'next/link';

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-[70vh] max-w-xl flex-col justify-center px-6">
      <p className="font-mono text-xs uppercase tracking-wider text-graphite">404 · no such page</p>
      <h1 className="mt-3 text-4xl font-bold tracking-tight">Nothing extracted here</h1>
      <p className="mt-3 text-graphite">
        The address does not match a section. The gate, the scan demo and the benchmark are all on
        the landing page.
      </p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link href="/" className="btn-primary">
          Back to TrustGate
        </Link>
        <Link href="/dashboard" className="btn-ghost">
          Benchmark dashboard
        </Link>
      </div>
    </main>
  );
}
