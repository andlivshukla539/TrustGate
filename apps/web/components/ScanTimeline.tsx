const STAGES = [
  { id: 'ingest', label: 'Ingest PDF bytes' },
  { id: 'extract', label: 'Char-level extraction (PyMuPDF)' },
  { id: 'checks', label: '6 deterministic checks' },
  { id: 'quarantine', label: 'Quarantine threat spans' },
  { id: 'spotlight', label: 'Section spotlighting' },
  { id: 'llm', label: 'Hardened LLM scoring' },
];

export default function ScanTimeline({ active, skipped = false }: { active: number; skipped?: boolean }) {
  return (
    <ol className="space-y-3">
      {STAGES.map((s, i) => {
        const state =
          i < active ? 'done' : i === active ? (skipped ? 'skipped' : 'active') : 'todo';
        return (
          <li key={s.id} className="flex items-center gap-3" aria-current={state === 'active' ? 'step' : undefined}>
            <span
              className={`grid h-6 w-6 shrink-0 place-items-center rounded-full border text-xs font-medium ${
                state === 'done'
                  ? 'border-safe bg-safe-wash text-safe'
                  : state === 'active'
                    ? 'animate-pulse border-gate bg-gate-wash text-gate'
                    : state === 'skipped'
                      ? 'border-dashed border-rule text-graphite/70'
                      : 'border-rule text-graphite/70'
              }`}
            >
              {state === 'done' ? '✓' : state === 'skipped' ? '–' : i + 1}
            </span>
            <span className={`text-sm ${state === 'todo' ? 'text-graphite/60' : 'text-ink'}`}>
              {s.label}
              {state === 'skipped' && <span className="ml-1.5 text-xs text-graphite">not run</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
