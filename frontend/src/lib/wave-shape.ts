export type SignalState = "idle" | "working" | "done";

/** The app's fixed, song-like waveform: quiet start, two swells, quiet end. Heights from 0 to 1. */
export function waveShape(count: number): number[] {
  return Array.from({ length: count }, (_, i) => {
    const t = i / (count - 1);
    const swell = Math.sin(Math.PI * t) * (0.55 + 0.45 * Math.sin(t * Math.PI * 4.2 + 0.6) ** 2);
    const detail = 0.62 + 0.38 * Math.abs(Math.sin(t * 168) * Math.cos(t * 62));
    return Math.max(0.06, swell * detail);
  });
}
