'use client';

import { useEffect, useState } from 'react';
import AnimatedCounter from './AnimatedCounter';

/** 270-degree SVG gauge. `danger` means the scan found threats. */
export default function ScoreGauge({
  value,
  size = 140,
  label,
  danger = false,
}: {
  value: number; // 0-100
  size?: number;
  label: string;
  danger?: boolean;
}) {
  const stroke = 10;
  const r = (size - stroke) / 2;
  const c = size / 2;
  const v = Math.max(0, Math.min(100, value));
  const [shown, setShown] = useState(0);
  useEffect(() => setShown(v), [v]);
  const color = danger ? '#D42A1A' : '#0B8A5F';
  // 270-degree arc from bottom-left (135deg) clockwise to bottom-right (45deg).
  const rad = (d: number) => (d * Math.PI) / 180;
  const pt = (d: number) => `${c + r * Math.cos(rad(d))} ${c + r * Math.sin(rad(d))}`;
  const arc = `M ${pt(135)} A ${r} ${r} 0 1 1 ${pt(45)}`;

  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          role="img"
          aria-label={`${label}: ${Math.round(v)} out of 100`}
        >
          <path d={arc} fill="none" stroke="#D9DCE4" strokeWidth={stroke} strokeLinecap="round" />
          <path
            d={arc}
            fill="none"
            stroke={color}
            strokeWidth={stroke}
            strokeLinecap="round"
            pathLength={1}
            strokeDasharray={1}
            strokeDashoffset={1 - shown / 100}
            style={{ transition: 'stroke-dashoffset 0.9s ease-out' }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <AnimatedCounter target={Math.round(v)} className="text-4xl font-bold tabular-nums" />
          <span className="text-xs text-graphite">out of 100</span>
        </div>
      </div>
      <span className="text-sm font-medium text-graphite">{label}</span>
    </div>
  );
}
