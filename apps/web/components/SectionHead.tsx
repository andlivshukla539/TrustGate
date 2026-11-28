import { Hidden } from '@/lib/layer';

export default function SectionHead({
  title,
  lead,
  hidden,
  invert = false,
}: {
  title: string;
  lead?: string;
  /** A harmless demo line that only the text layer contains. */
  hidden?: string;
  invert?: boolean;
}) {
  return (
    <header className="mb-12 max-w-3xl">
      <h2 className="text-balance text-4xl font-bold leading-[1.02] tracking-tight md:text-6xl">{title}</h2>
      {lead && <p className={`mt-4 max-w-2xl text-lg ${invert ? 'text-white/70' : 'text-graphite'}`}>{lead}</p>}
      {hidden && <Hidden text={hidden} invert={invert} />}
    </header>
  );
}
