import { ArrowDown, ArrowUp, Pause, Play, Volume2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Song } from "@/lib/remix/api";
import { formatTime, type DraftTrack, type Placed } from "@/lib/remix/draft";
import { TimeField } from "./TimeField";
import { Trimmer } from "./Trimmer";

interface Props {
  item: Placed;
  index: number;
  count: number;
  playing: boolean;
  playhead: number | null;
  onChange: (change: Partial<DraftTrack>) => void;
  onMove: (by: -1 | 1) => void;
  onRemove: () => void;
  onPlay: () => void;
  onSeek: (seconds: number) => void;
  onReimport: (song: Song) => void;
}

export function SectionRow({ item, index, count, playing, playhead, onChange, onMove, onRemove, onPlay, onSeek, onReimport }: Props) {
  const { track, song, rate, length } = item;
  const title = song?.title ?? "Song";
  const name = `section ${index + 1}, ${title}`;
  if (!song) return null;

  return (
    <div>
      <div className="flex items-center gap-1">
        <h3 className="min-w-0 flex-1 truncate text-sm font-semibold">
          <span className="mr-2 tabular-nums text-muted-foreground">{index + 1}</span>
          <bdi>{title}</bdi>
        </h3>
        <Button variant="ghost" size="icon" disabled={index === 0} onClick={() => onMove(-1)} title="Move up (Alt+↑)" aria-label={`Move up ${name}`}>
          <ArrowUp />
        </Button>
        <Button variant="ghost" size="icon" disabled={index === count - 1} onClick={() => onMove(1)} title="Move down (Alt+↓)" aria-label={`Move down ${name}`}>
          <ArrowDown />
        </Button>
        <Button variant="ghost" size="icon" onClick={onRemove} title="Remove from remix" aria-label={`Remove ${name}`}>
          <X />
        </Button>
      </div>

      {song.status !== "ready" && (
        <p className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-warning">
          {song.status === "expired"
            ? "This song's file was deleted to save space."
            : song.status === "failed"
              ? `This song could not be imported. ${song.error ?? ""}`
              : "This song is being imported."}
          {(song.status === "expired" || song.status === "failed") && (
            <Button variant="outline" size="sm" onClick={() => onReimport(song)}>{song.youtubeId ? "Import again" : "Choose the file again"}</Button>
          )}
        </p>
      )}

      <Trimmer song={song} start={track.startSeconds} end={track.endSeconds} playhead={playhead} onChange={onChange} onSeek={onSeek} />

      <div className="mt-3.5 flex flex-wrap items-center gap-x-4 gap-y-3">
        <Button variant="outline" size="sm" className="w-20 max-sm:w-full" onClick={onPlay} disabled={!song.mediaUrl} aria-label={`${playing ? "Pause" : "Play"} ${name}`}>
          {playing ? <Pause /> : <Play />}
          {playing ? "Pause" : "Play"}
        </Button>
        <div className="flex items-center gap-3 sm:gap-4">
          <TimeField label="Start" describedBy={name} value={track.startSeconds} onCommit={(startSeconds) => onChange({ startSeconds })} />
          <TimeField label="End" describedBy={name} value={track.endSeconds} onCommit={(endSeconds) => onChange({ endSeconds })} />
        </div>
        <label className="flex items-center gap-2 text-sm text-muted-foreground" title="Volume. Songs are already matched in loudness.">
          <Volume2 aria-hidden className="h-4 w-4" />
          <input
            type="range"
            min={-12}
            max={12}
            step={1}
            value={track.gainDb}
            aria-label={`Volume, ${name}`}
            aria-valuetext={`${track.gainDb} decibels`}
            onChange={(e) => onChange({ gainDb: Number(e.target.value) })}
            className="w-24 pointer-coarse:h-11"
          />
          <span className="w-12 tabular-nums">{track.gainDb > 0 ? "+" : ""}{track.gainDb} dB</span>
        </label>
        <span className="ml-auto text-sm tabular-nums text-muted-foreground">
          {formatTime(length)}
          {rate !== 1 && ` at ${Math.round(rate * 100)}% speed`}
        </span>
      </div>
    </div>
  );
}
