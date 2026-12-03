import type { Severity } from '@/lib/types';
import { THREAT_TYPE_LABELS } from '@/lib/types';

const SEV_STYLE: Record<Severity, string> = {
  critical: 'bg-flag text-white',
  high: 'bg-flag-wash text-flag',
  medium: 'bg-caution-wash text-caution',
  low: 'bg-gate-wash text-gate',
};

export default function ThreatBadge({
  type,
  severity,
  count,
}: {
  type: string;
  severity: Severity;
  /** Collapses repeated findings of the same class into one badge. */
  count?: number;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium ${SEV_STYLE[severity]}`}
    >
      {THREAT_TYPE_LABELS[type] ?? type}
      {count && count > 1 ? <span className="font-mono text-[11px] opacity-80">×{count}</span> : null}
      <span className="font-mono text-[11px] opacity-75">{severity}</span>
    </span>
  );
}
