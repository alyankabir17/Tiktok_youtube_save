import { memo, useMemo } from "react";

/** Reduce the stored levels to `bars` values, keeping the peaks. */
function resample(levels: number[], bars: number): number[] {
  return Array.from({ length: bars }, (_, i) => {
    const from = Math.floor((i * levels.length) / bars);
    const to = Math.max(from + 1, Math.floor(((i + 1) * levels.length) / bars));
    return Math.max(...levels.slice(from, to));
  });
}

interface Props {
  levels: number[];
  bars: number;
  /** Scales each bar by its position from 0 to 1, for drawing fades */
  shape?: (at: number) => number;
  /** Raises the bars around this position, from 0 to 1, as the playhead passes */
  lift?: number | null;
  className?: string;
}

export const Waveform = memo(function Waveform({ levels, bars, shape, lift = null, className }: Props) {
  const heights = useMemo(
    () => resample(levels.length ? levels : [0], bars).map((level, i) => Math.max(3, level ** 1.4 * 92 * (shape?.((i + 0.5) / bars) ?? 1))),
    [levels, bars, shape],
  );
  const path = heights
    .map((height, i) => {
      const raised = lift === null ? height : Math.min(100, height * (1 + 0.45 * Math.exp(-((i + 0.5 - lift * bars) ** 2) / 6)));
      return `M${i * 3} ${50 - raised / 2}h2v${raised}h-2z`;
    })
    .join("");
  return (
    <svg aria-hidden viewBox={`0 0 ${bars * 3 - 1} 100`} preserveAspectRatio="none" className={className}>
      <path d={path} fill="currentColor" />
    </svg>
  );
});
