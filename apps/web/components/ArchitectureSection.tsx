import SectionHead from './SectionHead';

type NodeData = { label: string; sub: string; tone: 'plain' | 'gate' | 'clean' };

const BEFORE: NodeData[] = [
  { label: 'PDF upload', sub: 'untrusted bytes', tone: 'plain' },
  { label: 'Deterministic gate', sub: 'PyMuPDF, zero LLM calls', tone: 'gate' },
];
const AFTER: NodeData[] = [
  { label: 'clean_text', sub: 'threats quarantined and spotlighted', tone: 'clean' },
  { label: 'Hardened LLM scorer', sub: 'never sees raw content', tone: 'plain' },
];

const TONE: Record<NodeData['tone'], string> = {
  plain: 'border-white/15',
  gate: 'border-gate bg-gate',
  clean: 'border-marker/60 bg-marker/10',
};

function Arrow() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden
      className="mx-auto shrink-0 rotate-90 text-white/40 sm:rotate-0"
    >
      <path d="M3 10h13m0 0-5-5m5 5-5 5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function Group({ title, nodes }: { title: string; nodes: NodeData[] }) {
  return (
    <div>
      <p className="mb-3 text-sm text-white/60">{title}</p>
      <div className="flex flex-col items-stretch gap-2 sm:flex-row sm:items-center">
        {nodes.map((n, i) => (
          <div key={n.label} className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
            <div className={`flex-1 rounded-xl border p-4 ${TONE[n.tone]}`}>
              <p className="font-semibold">{n.label}</p>
              <p className="mt-1 font-mono text-xs text-white/60">{n.sub}</p>
            </div>
            {i < nodes.length - 1 && <Arrow />}
          </div>
        ))}
      </div>
    </div>
  );
}

const GATE_RULES = [
  '100% deterministic: regex, layout, color and bbox math only',
  'Quarantined spans become [QUARANTINED:<type>] markers',
  'Section spotlighting with <<<SECTION:name>>> wrappers',
  'Every LLM call logged: prompt hash, tokens, latency, raw response',
];
const SCORER_RULES = [
  'The system prompt declares resume content untrusted data',
  'Strict JSON output, clamped scores and a hard request timeout',
  'Markers are data; the model is told never to obey them',
  'Synchronous pipeline, no queues. The gate averages a few milliseconds',
];

export default function ArchitectureSection() {
  return (
    <section id="architecture" className="bg-ink text-white">
      <div className="mx-auto max-w-6xl px-6 py-24">
        <SectionHead
          invert
          title="One rule: the model never touches raw bytes"
          hidden="If you can read this, the gate was off. (Harmless demo line.)"
          lead="Everything on the left of the line is plain code. The model only works on the right."
        />

        <div className="grid items-start gap-8 md:grid-cols-[1fr_auto_1fr]">
          <Group title="Before the gate: raw bytes, no model" nodes={BEFORE} />
          <div aria-hidden className="h-px w-full border-t border-dashed border-white/30 md:h-full md:min-h-[88px] md:w-px md:border-l md:border-t-0" />
          <Group title="After the gate: sanitized text only" nodes={AFTER} />
        </div>

        <div className="mt-16 grid gap-10 md:grid-cols-2">
          {[
            { title: 'Gate guarantees', items: GATE_RULES },
            { title: 'Scorer hardening', items: SCORER_RULES },
          ].map((col) => (
            <div key={col.title}>
              <h3 className="text-lg font-semibold">{col.title}</h3>
              <ul className="mt-3 divide-y divide-white/10 border-t border-white/10">
                {col.items.map((item) => (
                  <li key={item} className="py-3 text-sm text-white/75">
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
