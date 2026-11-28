import type { Severity } from '@/lib/types';
import { THREAT_TYPE_LABELS } from '@/lib/types';

const SEV_STYLE: Record<Severity, string> = {
  critical: 'bg-flag text-white',
  high: 'bg-flag-wash text-flag',
  medium: 'bg-caution-wash text-caution',
  low: 'bg-gate-wash text-gate',
};

export default function ThreatBadge({ type, severity }: { type: string; severity: Severity }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium ${SEV_STYLE[severity]}`}
    >
      {THREAT_TYPE_LABELS[type] ?? type}
      <span className="font-mono text-[11px] opacity-75">{severity}</span>
    </span>
  );
}
