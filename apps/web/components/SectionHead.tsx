import { Hidden } from '@/lib/layer';

export default function SectionHead({
  title,
  lead,
  hidden,
  invert = false,
  compact = false,
}: {
  title: string;
  lead?: string;
  /** A harmless demo line that only the text layer contains. */
  hidden?: string;
  invert?: boolean;
  /** For a section reused inside a tool page, where a marketing headline is too loud. */
  compact?: boolean;
}) {
  return (
    <header className={compact ? 'mb-8 max-w-3xl' : 'mb-12 max-w-3xl'}>
      <h2
        className={
          compact
            ? 'text-2xl font-bold tracking-tight'
            : 'text-balance text-4xl font-bold leading-[1.02] tracking-tight md:text-6xl'
        }
      >
        {title}
      </h2>
      {lead && (
        <p
          className={`max-w-2xl ${compact ? 'mt-2 text-sm' : 'mt-4 text-lg'} ${
            invert ? 'text-white/70' : 'text-graphite'
          }`}
        >
          {lead}
        </p>
      )}
      {hidden && <Hidden text={hidden} invert={invert} />}
    </header>
  );
}
