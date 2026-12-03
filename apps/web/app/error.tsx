'use client';

import Link from 'next/link';

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  // Production builds replace server errors with a paragraph of framework text;
  // say what happened in one line and keep the reference id instead.
  const detail = error.message.startsWith('An error occurred in the Server Components render')
    ? 'The server stopped rendering before the page finished.'
    : error.message;

  return (
    <main className="mx-auto flex min-h-[70vh] max-w-xl flex-col justify-center px-6">
      <p className="font-mono text-xs uppercase tracking-wider text-graphite">render failed</p>
      <h1 className="mt-3 text-4xl font-bold tracking-tight">This page could not be built</h1>
      <p className="mt-3 text-graphite">
        The gate itself runs on the API; this is the page shell failing to render. Retry, or start
        the API if the section needs live data.
      </p>
      <p className="mt-4 break-all rounded-lg bg-sheet px-3 py-2 font-mono text-xs text-flag">
        {detail}
        {error.digest ? ` · reference ${error.digest}` : ''}
      </p>
      <div className="mt-6 flex flex-wrap gap-3">
        <button type="button" className="btn-primary" onClick={reset}>
          Try again
        </button>
        <Link href="/" className="btn-ghost">
          Back to the landing page
        </Link>
      </div>
    </main>
  );
}
