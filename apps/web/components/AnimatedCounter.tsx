'use client';

import { useEffect, useRef, useState } from 'react';

export default function AnimatedCounter({
  target,
  duration = 1.2,
  className = '',
}: {
  target: number;
  duration?: number;
  className?: string;
}) {
  const [display, setDisplay] = useState(0);
  const from = useRef(0);

  // Animates from whatever is currently shown to the new target,
  // so repeated updates count up instead of jumping.
  useEffect(() => {
    const startValue = from.current;
    let start: number | null = null;
    let raf = 0;
    const step = (ts: number) => {
      if (start === null) start = ts;
      const p = Math.min(1, (ts - start) / (duration * 1000));
      const v = Math.round(startValue + (target - startValue) * (1 - Math.pow(1 - p, 3)));
      from.current = v;
      setDisplay(v);
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);

  return <span className={className}>{display.toLocaleString()}</span>;
}
