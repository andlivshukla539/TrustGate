import Link from 'next/link';

export default function Footer() {
  return (
    <footer className="bg-ink text-white/60">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 border-t border-white/10 px-6 py-10 text-sm sm:flex-row sm:items-center sm:justify-between">
        <p>TrustGate checks every resume with fixed rules before any model reads it.</p>
        <Link href="/dashboard" className="font-medium text-white hover:text-marker">
          Open the benchmark dashboard
        </Link>
      </div>
    </footer>
  );
}
