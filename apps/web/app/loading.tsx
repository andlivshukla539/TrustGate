export default function Loading() {
  return (
    <main className="mx-auto max-w-6xl px-6 pt-28" aria-busy="true" aria-label="Loading">
      <div className="h-4 w-24 animate-pulse rounded bg-rule" />
      <div className="mt-6 h-14 w-3/4 animate-pulse rounded bg-rule" />
      <div className="mt-4 h-5 w-1/2 animate-pulse rounded bg-rule" />
      <div className="mt-12 grid gap-6 lg:grid-cols-[300px_1fr]">
        <div className="space-y-2">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-11 animate-pulse rounded-xl bg-rule" />
          ))}
        </div>
        <div className="h-80 animate-pulse rounded-panel bg-rule" />
      </div>
    </main>
  );
}
