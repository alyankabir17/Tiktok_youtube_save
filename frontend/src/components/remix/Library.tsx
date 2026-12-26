import { useMemo, useRef, useState, useEffect, type RefObject } from "react";
import { AlertCircle, Plus, RotateCcw, Search, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { WorkingBar } from "@/components/common/WorkingBar";
import { isImporting, type Song } from "@/lib/remix/api";
import { deadline, formatTime } from "@/lib/remix/draft";
import type { FileCopy } from "@/lib/remix/useFiles";
import { Waveform } from "./Waveform";

const STATUS = { queued: "Waiting to import", downloading: "Downloading", analyzing: "Measuring tempo and loudness" } as const;

function statusText(song: Song): string {
  const text = song.status === "analyzing" && !song.youtubeId ? "Preparing and measuring" : STATUS[song.status as keyof typeof STATUS];
  return song.progress === null ? text : `${text} ${song.progress}%`;
}

/** The video's picture, or the shape of the song when it came from a file. */
function Cover({ song }: { song: Song }) {
  return (
    <span className="well relative block h-9 w-16 shrink-0 overflow-hidden rounded-md">
      {song.youtubeId ? (
        <img src={`https://i.ytimg.com/vi/${song.youtubeId}/default.jpg`} alt="" loading="lazy" width={64} height={36} className="h-full w-full object-cover" />
      ) : (
        song.waveform && <Waveform levels={song.waveform} bars={16} className="absolute inset-1 h-7 w-14 text-primary" />
      )}
    </span>
  );
}

interface Props {
  songs: Song[];
  copies: FileCopy[];
  loading: boolean;
  full: boolean;
  searchRef: RefObject<HTMLInputElement | null>;
  onImport: () => void;
  onAdd: (song: Song) => void;
  onRetry: (song: Song) => void;
  onDelete: (song: Song) => void;
}

export function Library({ songs, copies, loading, full, searchRef, onImport, onAdd, onRetry, onDelete }: Props) {
  const [query, setQuery] = useState("");
  const shown = useMemo(() => {
    const words = query.trim().toLocaleLowerCase();
    return words ? songs.filter((s) => s.title.toLocaleLowerCase().includes(words)) : songs;
  }, [songs, query]);

  const waiting = copies.filter((c) => !c.done && !c.error);

  // Say when an import finishes, for screen readers
  const busy = songs.filter(isImporting).length;
  const before = useRef(busy);
  const [news, setNews] = useState("");
  useEffect(() => {
    if (busy < before.current) setNews(busy ? `${busy} songs left to import` : "All imports finished");
    before.current = busy;
  }, [busy]);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex gap-2 p-3">
        <div className="relative min-w-0 flex-1">
          <Search aria-hidden className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            ref={searchRef}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search songs"
            aria-label="Search songs"
            title="Press / to search"
            className="pl-9"
          />
        </div>
        <Button onClick={onImport} variant={songs.length ? "outline" : "default"}>Import songs</Button>
      </div>
      <p className="sr-only" role="status">{news}</p>

      <ul className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden border-t" aria-label="Songs">
        {waiting.filter((c) => !c.songId).map((copy) => (
          <li key={copy.id} className="flex items-center gap-3 border-b py-2 pl-3 pr-4">
            <span className="well h-9 w-16 shrink-0 rounded-md" />
            <span className="min-w-0 flex-1">
              <span dir="auto" className="block truncate text-left text-sm font-medium">{copy.name}</span>
              <span className="mt-1 block text-xs text-muted-foreground">
                {copy.percent === null ? "Waiting to copy" : `Copying ${copy.percent}%`}
                {copy.percent !== null && <span className="mt-1 block"><WorkingBar label={`Copying ${copy.name}`} percent={copy.percent} /></span>}
              </span>
            </span>
          </li>
        ))}
        {loading &&
          [0, 1, 2, 3, 4].map((i) => (
            <li key={i} aria-hidden className="flex items-center gap-3 border-b p-3">
              <div className="placeholder-pulse h-9 w-16 rounded-sm" />
              <div className="placeholder-pulse h-4 w-1/2 rounded-sm" />
            </li>
          ))}
        {!loading && songs.length === 0 && waiting.length === 0 && (
          <li className="p-4 text-sm text-muted-foreground">
            Your library is empty. Import songs from your YouTube channel or from this laptop to start a remix.
          </li>
        )}
        {songs.length > 0 && shown.length === 0 && (
          <li className="p-4 text-sm text-muted-foreground">No song title contains “{query}”.</li>
        )}
        {shown.map((song) => {
          const usable = song.status === "ready";
          const copy = waiting.find((c) => c.songId === song.id);
          const again = song.youtubeId ? "Import again" : "Choose the file again";
          return (
            <li key={song.id} className="group flex items-center gap-1 border-b pr-2 transition-colors hover:bg-accent/60">
              <button
                type="button"
                disabled={!usable || full}
                onClick={() => onAdd(song)}
                aria-label={`Add ${song.title} to the remix`}
                className="flex min-w-0 flex-1 items-center gap-3 rounded-md py-2 pl-3 text-left -outline-offset-2 disabled:cursor-default"
              >
                <Cover song={song} />
                <span className="min-w-0 flex-1">
                  <span dir="auto" className="block truncate text-sm font-medium" title={song.title}>{song.title}</span>
                  {copy || isImporting(song) ? (
                    <span className="mt-1 block text-xs text-muted-foreground">
                      {copy ? `Copying the file ${copy.percent ?? 0}%` : statusText(song)}
                      {song.status !== "queued" && (
                        <span className="mt-1 block">
                          <WorkingBar label={`Importing ${song.title}`} percent={copy ? copy.percent : song.progress} />
                        </span>
                      )}
                    </span>
                  ) : song.status === "failed" ? (
                    <span className="mt-0.5 flex gap-1 text-xs text-destructive [overflow-wrap:anywhere]">
                      <AlertCircle aria-hidden className="mt-0.5 h-3 w-3 shrink-0" />
                      {song.error ?? "Import failed."}
                    </span>
                  ) : song.status === "expired" ? (
                    <span className="block text-xs text-warning">File deleted. {again} to use it.</span>
                  ) : (
                    <span className="flex gap-3 text-xs tabular-nums text-muted-foreground" title={song.expiresAt ? `File is deleted at ${deadline(song.expiresAt)}` : undefined}>
                      <span>{formatTime(song.durationSeconds ?? 0)}</span>
                      <span>{song.bpm ? `${Math.round(song.bpm)} BPM` : "No steady beat"}</span>
                    </span>
                  )}
                </span>
                {usable && !full && (
                  <Plus aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground transition-colors group-hover:text-primary" />
                )}
              </button>
              {(song.status === "failed" || song.status === "expired") && !copy && (
                <Button variant="ghost" size="icon" onClick={() => onRetry(song)} title={again} aria-label={`${again}: ${song.title}`}>
                  <RotateCcw />
                </Button>
              )}
              {!isImporting(song) && (
                <Button variant="ghost" size="icon" onClick={() => onDelete(song)} title="Delete song" aria-label={`Delete ${song.title}`}>
                  <Trash2 />
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
