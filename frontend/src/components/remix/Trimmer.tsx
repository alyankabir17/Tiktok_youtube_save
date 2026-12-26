import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { useReducedMotion } from "framer-motion";
import type { Song } from "@/lib/remix/api";
import { formatTime, MIN_SECTION } from "@/lib/remix/draft";
import { Waveform } from "./Waveform";

const BARS = 200;

interface Props {
  song: Song;
  start: number;
  end: number;
  playhead: number | null;
  onChange: (range: { startSeconds?: number; endSeconds?: number }) => void;
  onSeek: (seconds: number) => void;
}

/** The whole song, with handles around the part that goes into the remix. */
export function Trimmer({ song, start, end, playhead, onChange, onSeek }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const still = useReducedMotion();
  const duration = song.durationSeconds || 1;
  const percent = (seconds: number) => `${(seconds / duration) * 100}%`;
  const levels = song.waveform ?? [];

  const secondsAt = (e: PointerEvent) => {
    const { left, width } = box.current!.getBoundingClientRect();
    return Math.min(duration, Math.max(0, ((e.clientX - left) / width) * duration));
  };

  const handle = (edge: "start" | "end") => {
    const value = edge === "start" ? start : end;
    const low = edge === "start" ? 0 : start + MIN_SECTION;
    const high = edge === "start" ? end - MIN_SECTION : duration;
    const move = (seconds: number) =>
      onChange({ [edge === "start" ? "startSeconds" : "endSeconds"]: Math.min(high, Math.max(low, seconds)) });
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.altKey) return;
      const step = { ArrowLeft: -0.1, ArrowDown: -0.1, ArrowRight: 0.1, ArrowUp: 0.1 }[e.key];
      if (step) move(value + step * (e.shiftKey ? 50 : 1));
      else if (e.key === "Home") move(low);
      else if (e.key === "End") move(high);
      else return;
      e.preventDefault();
    };
    return (
      <div
        role="slider"
        tabIndex={0}
        aria-label={`${edge === "start" ? "Start" : "End"} of ${song.title}`}
        aria-valuemin={Math.round(low)}
        aria-valuemax={Math.round(high)}
        aria-valuenow={Math.round(value * 10) / 10}
        aria-valuetext={formatTime(value, true)}
        onKeyDown={onKeyDown}
        onPointerDown={(e) => {
          e.stopPropagation();
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => e.currentTarget.hasPointerCapture(e.pointerId) && move(secondsAt(e))}
        className="group/handle absolute -inset-y-1 z-10 w-6 -translate-x-1/2 cursor-ew-resize touch-none rounded-md active:cursor-grabbing pointer-coarse:w-11"
        style={{ left: percent(value) }}
      >
        <span className="grip absolute inset-y-0 left-1/2 w-3 -translate-x-1/2 rounded-sm" />
      </div>
    );
  };

  return (
    <div
      ref={box}
      className="well relative h-16 cursor-pointer select-none rounded-xl"
      onPointerDown={(e) => {
        if (e.button !== 0) return;
        const at = secondsAt(e);
        if (at >= start && at <= end) onSeek(at);
      }}
    >
      <Waveform levels={levels} bars={BARS} className="absolute inset-0 h-full w-full text-input/60" />
      <div
        aria-hidden
        className="song-plate absolute inset-y-0.5 rounded-sm"
        style={{ left: percent(start), width: `${((end - start) / duration) * 100}%` }}
      />
      <div
        className="absolute inset-0 text-primary"
        style={{ clipPath: `inset(0 ${100 - (end / duration) * 100}% 0 ${(start / duration) * 100}%)` }}
      >
        <Waveform levels={levels} bars={BARS} lift={playhead === null || still ? null : playhead / duration} className="h-full w-full" />
      </div>
      {playhead !== null && (
        <span aria-hidden className="playhead pointer-events-none absolute inset-y-0 z-20" style={{ left: percent(playhead) }} />
      )}
      {handle("start")}
      {handle("end")}
    </div>
  );
}
