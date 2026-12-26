import { useState, type FormEvent } from "react";
import { AlertCircle, Laptop, Youtube } from "lucide-react";
import { Segmented } from "@/components/common/Segmented";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorText, type useRemixActions } from "@/lib/remix/api";
import { formatTime } from "@/lib/remix/draft";
import type { useFiles } from "@/lib/remix/useFiles";
import { FileImport } from "./FileImport";

const LAST_SOURCE = "videosave_remix_source";
const MOST = 100; // per import, set by the backend

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  actions: ReturnType<typeof useRemixActions>;
  files: ReturnType<typeof useFiles>;
}

export function ImportDialog({ open, onOpenChange, actions, files }: Props) {
  const { scan, importSongs } = actions;
  const [from, setFrom] = useState<"youtube" | "laptop">("youtube");
  const [source, setSource] = useState(() => localStorage.getItem(LAST_SOURCE) ?? "");
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [filter, setFilter] = useState("");
  const found = scan.data ?? [];
  const available = found.filter((s) => !s.inLibrary);
  const shown = found.filter((s) => s.title.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()));

  const search = (e: FormEvent) => {
    e.preventDefault();
    if (!source.trim()) return;
    setPicked(new Set());
    setFilter("");
    importSongs.reset();
    scan.mutate(source.trim(), {
      onSuccess: (songs) => {
        localStorage.setItem(LAST_SOURCE, source.trim());
        if (songs.length === 1 && !songs[0].inLibrary) setPicked(new Set([songs[0].youtubeId]));
      },
    });
  };

  const close = (next: boolean) => {
    if (!next) {
      scan.reset();
      importSongs.reset();
      setPicked(new Set());
      files.clearFinished();
    }
    onOpenChange(next);
  };

  const toggle = (id: string, on: boolean) =>
    setPicked((old) => {
      const next = new Set(old);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });

  const error = scan.error ?? importSongs.error;

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="flex max-h-[85dvh] max-w-2xl flex-col gap-4">
        <DialogHeader>
          <DialogTitle>Import songs</DialogTitle>
          <DialogDescription>
            Songs are copied to this computer only, and deleted after a while to save space.
          </DialogDescription>
        </DialogHeader>
        <Segmented
          id="import-from"
          label="Import from"
          value={from}
          onChange={setFrom}
          options={{ youtube: <><Youtube aria-hidden /> YouTube</>, laptop: <><Laptop aria-hidden /> From this laptop</> }}
        />
        {from === "laptop" ? <FileImport files={files} onClose={() => close(false)} /> : <>
        <form onSubmit={search}>
          <Label htmlFor="source">Your YouTube channel, or a playlist or video link</Label>
          <div className="mt-1 flex gap-2">
            <Input id="source" value={source} onChange={(e) => setSource(e.target.value)} placeholder="@yourchannel" autoComplete="off" className="min-w-0 flex-1" />
            <Button type="submit" variant={found.length ? "outline" : "default"} disabled={scan.isPending || !source.trim()}>
              {scan.isPending ? "Looking…" : "Find songs"}
            </Button>
          </div>
        </form>

        {error && (
          <p role="alert" className="flex items-start gap-2 text-sm text-destructive">
            <AlertCircle aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
            {errorText(error)}
          </p>
        )}
        {scan.isPending && (
          <div role="status" aria-label="Looking for songs" className="space-y-2">
            {[0, 1, 2, 3].map((i) => <div key={i} className="placeholder-pulse h-10 rounded-sm" />)}
          </div>
        )}
        {scan.isSuccess && found.length === 0 && <p className="text-sm text-muted-foreground">There are no public videos at this link.</p>}
        {scan.isError && <p className="text-sm text-muted-foreground">If YouTube is blocking this, you can add the songs from files on this laptop instead.</p>}

        {found.length > 0 && (
          <>
            <div className="flex flex-wrap items-center gap-3">
              <Input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter by title" aria-label="Filter by title" className="w-56" />
              <span className="text-sm tabular-nums text-muted-foreground">
                {found.length} {found.length === 1 ? "video" : "videos"} found
              </span>
              <Button
                variant="ghost"
                size="sm"
                className="ml-auto"
                disabled={!available.length}
                onClick={() => setPicked(picked.size ? new Set() : new Set(shown.filter((s) => !s.inLibrary).slice(0, MOST).map((s) => s.youtubeId)))}
              >
                {picked.size ? "Clear selection" : "Select all shown"}
              </Button>
            </div>
            <ul className="well min-h-0 flex-1 overflow-y-auto rounded-xl">
              {shown.map((song) => (
                <li key={song.youtubeId} className="border-b border-foreground/10 last:border-0">
                  <label className={`flex min-h-11 items-center gap-3 px-3 text-sm ${song.inLibrary ? "text-muted-foreground" : "cursor-pointer hover:bg-card/60"}`}>
                    <Checkbox
                      checked={song.inLibrary || picked.has(song.youtubeId)}
                      disabled={song.inLibrary}
                      onCheckedChange={(on) => toggle(song.youtubeId, on === true)}
                    />
                    <span className="min-w-0 flex-1 truncate"><bdi>{song.title}</bdi></span>
                    {song.inLibrary && <span className="text-xs">In your library</span>}
                    <span className="w-12 text-right tabular-nums text-muted-foreground">
                      {song.durationSeconds ? formatTime(song.durationSeconds) : ""}
                    </span>
                  </label>
                </li>
              ))}
            </ul>
            <div className="flex items-center justify-end gap-3">
              {picked.size > MOST && <span className="text-sm text-warning">Import up to {MOST} at a time.</span>}
              <Button
                disabled={!picked.size || picked.size > MOST || importSongs.isPending}
                onClick={() => importSongs.mutate(found.filter((s) => picked.has(s.youtubeId)), { onSuccess: () => close(false) })}
              >
                {importSongs.isPending ? "Adding…" : picked.size ? `Import ${picked.size} ${picked.size === 1 ? "song" : "songs"}` : "Import songs"}
              </Button>
            </div>
          </>
        )}
        </>}
      </DialogContent>
    </Dialog>
  );
}
