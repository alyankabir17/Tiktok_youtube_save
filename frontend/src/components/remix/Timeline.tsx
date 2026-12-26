import { useMemo } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { formatTime, type Placed } from "@/lib/remix/draft";
import { cn } from "@/lib/utils";
import { Waveform } from "./Waveform";

const GLIDE = { duration: 0.25, ease: [0.22, 1, 0.36, 1] as const };

interface Props {
  placed: Placed[];
  total: number;
  activeKey: string | null;
  playhead: number | null; // seconds into the remix
  onSelect: (key: string) => void;
}

function Block({ item, index, total, active, lift, onSelect }: { item: Placed; index: number; total: number; active: boolean; lift: number | null; onSelect: () => void }) {
  const { track, song, from, length, fadeIn, fadeOut } = item;
  const levels = useMemo(() => {
    const all = song?.waveform ?? [];
    const duration = song?.durationSeconds || 1;
    return all.slice(
      Math.floor((track.startSeconds / duration) * all.length),
      Math.max(1, Math.ceil((track.endSeconds / duration) * all.length)),
    );
  }, [song, track.startSeconds, track.endSeconds]);
  const shape = useMemo(
    () => (at: number) => {
      const seconds = at * length;
      const rise = fadeIn && seconds < fadeIn ? Math.sin((seconds / fadeIn) * (Math.PI / 2)) : 1;
      const left = length - seconds;
      const fall = fadeOut && left < fadeOut ? Math.sin((left / fadeOut) * (Math.PI / 2)) : 1;
      return rise * fall;
    },
    [length, fadeIn, fadeOut],
  );
  const place = { left: `${(from / total) * 100}%`, width: `${(length / total) * 100}%` };
  return (
    <motion.button
      type="button"
      onClick={onSelect}
      initial={{ opacity: 0, ...place }}
      animate={{ opacity: 1, ...place }}
      exit={{ opacity: 0 }}
      transition={GLIDE}
      aria-label={`Section ${index + 1}, ${song?.title ?? "song"}, from ${formatTime(from)} to ${formatTime(from + length)}`}
      className={cn(
        "song-block absolute h-[52px] rounded-md text-left",
        index % 2 ? "bottom-2.5" : "top-1.5",
        active && "song-block-up z-[5]",
      )}
    >
      <Waveform levels={levels} bars={Math.max(6, Math.round((length / total) * 150))} shape={shape} lift={lift} className="absolute inset-x-1 bottom-0.5 h-8 w-[calc(100%-8px)]" />
      <span className="absolute inset-x-2 top-0.5 truncate text-xs font-semibold">
        {index + 1}. <bdi>{song?.title}</bdi>
      </span>
    </motion.button>
  );
}

/** The finished remix to scale. Sections sit on two lanes, so a crossfade shows as a real overlap. */
export function Timeline({ placed, total, activeKey, playhead, onSelect }: Props) {
  const still = useReducedMotion();
  const step = [5, 10, 15, 30, 60, 120, 300, 600].find((s) => total / s <= 8) ?? 1200;
  const marks = Array.from({ length: Math.floor(total / step) + 1 }, (_, i) => i * step).filter((m) => m < total * 0.95);
  return (
    <div role="group" aria-label="Timeline" className="-mx-3 z-30 bg-background px-3 pb-2 pt-1 lg:tall:sticky lg:tall:top-0">
      <div className="well rounded-xl px-2">
      <div className="relative h-[126px]">
        <AnimatePresence initial={false}>
          {placed.map((item, i) => (
            <Block key={item.track.key} item={item} index={i} total={total} active={item.track.key === activeKey} lift={!still && playhead !== null && item.track.key === activeKey ? (playhead - item.from) / item.length : null} onSelect={() => onSelect(item.track.key)} />
          ))}
        </AnimatePresence>
        {playhead !== null && (
          <span aria-hidden className="playhead pointer-events-none absolute inset-y-0 z-10" style={{ left: `${(playhead / total) * 100}%` }} />
        )}
      </div>
      </div>
      <div aria-hidden className="mt-1 px-2"><div className="relative h-5 text-xs tabular-nums text-muted-foreground">
        {marks.map((m) => (
          <span key={m} className="absolute top-0 border-l border-input pl-1 pt-0.5" style={{ left: `${(m / total) * 100}%` }}>
            {formatTime(m)}
          </span>
        ))}
      </div></div>
    </div>
  );
}
