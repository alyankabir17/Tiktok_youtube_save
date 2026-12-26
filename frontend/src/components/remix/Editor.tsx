import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, Film, Music } from "lucide-react";
import { Segmented } from "@/components/common/Segmented";
import { WaveStage } from "@/components/three/WaveStage";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { isRendering, type Remix, type Song } from "@/lib/remix/api";
import { needsMaking, place, tidy, type DraftTrack } from "@/lib/remix/draft";
import { calmScroll } from "@/lib/utils/calm-scroll";
import type { useRemixEditor } from "@/lib/remix/useRemixEditor";
import type { PlayerState } from "@/lib/remix/usePlayer";
import { cn } from "@/lib/utils";
import { ActionBar } from "./ActionBar";
import { CrossfadeField } from "./CrossfadeField";
import { Output } from "./Output";
import { SectionRow } from "./SectionRow";
import { Timeline } from "./Timeline";

const GLIDE = { duration: 0.25, ease: [0.22, 1, 0.36, 1] as const };

interface Props {
  editor: ReturnType<typeof useRemixEditor>;
  remix: Remix | null;
  songs: Map<string, Song>;
  player: PlayerState;
  making: boolean;
  onPlay: (track: DraftTrack) => void;
  onSeek: (track: DraftTrack, seconds: number) => void;
  onMake: () => void;
  onCancel: () => void;
  onReimport: (song: Song) => void;
  onBrowse: () => void;
}

export function Editor({ editor, remix, songs, player, making, onPlay, onSeek, onMake, onCancel, onReimport, onBrowse }: Props) {
  const { draft, setDraft } = editor;
  const { placed, total } = place(draft, songs);
  const busy = isRendering(remix);
  const count = draft.tracks.length;
  const changed = !!remix && needsMaking(remix, draft);
  const unavailable = placed.some((p) => p.song?.status !== "ready");
  const active = placed.find((p) => p.track.key === player.key);
  const playhead =
    active && active.song ? active.from + Math.max(0, player.time - active.track.startSeconds) / active.rate : null;

  const setTracks = (change: (tracks: DraftTrack[]) => DraftTrack[]) =>
    setDraft((d) => ({ ...d, tracks: tidy(change(d.tracks), songs) }));
  const patch = (key: string, change: Partial<DraftTrack>) =>
    setTracks((tracks) => tracks.map((t) => (t.key === key ? { ...t, ...change } : t)));
  const move = (index: number, by: number) =>
    setTracks((tracks) => {
      const next = [...tracks];
      const [item] = next.splice(index, 1);
      next.splice(index + by, 0, item);
      return next;
    });

  const blocker = count < 2 ? (count ? "Add one more song to make a remix." : null) : unavailable ? "Some songs need to be imported again first." : null;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <motion.div layoutScroll className="min-h-0 flex-1 overflow-y-auto px-4 [scrollbar-gutter:stable] md:px-6">
        <div inert={busy} className={cn("transition-opacity", busy && "opacity-60")}>
          <div className="flex flex-wrap items-center gap-3 py-3">
            <h1 className="min-w-48 flex-1">
              <span className="sr-only">Remix: {draft.title}</span>
              <Input
                dir="auto"
                value={draft.title}
                maxLength={200}
                aria-label="Remix title"
                onChange={(e) => setDraft((d) => ({ ...d, title: e.target.value }))}
                className="-ml-3 h-10 border-transparent bg-none bg-transparent text-xl shadow-none hover:border-input focus:border-input font-bold md:text-xl"
              />
            </h1>
            <p role="status" className="text-sm text-muted-foreground">
              {editor.error ? null : editor.saving ? "Saving…" : editor.id && !editor.dirty ? "Saved" : ""}
            </p>
            <Segmented
              id="remix-format"
              label="Make it a"
              value={draft.outputFormat}
              onChange={(outputFormat) => setDraft((d) => ({ ...d, outputFormat }))}
              options={{ mp4: <><Film aria-hidden /> Video</>, mp3: <><Music aria-hidden /> MP3</> }}
            />
          </div>

          {editor.error && (
            <p role="alert" className="mb-3 flex flex-wrap items-center gap-2 text-sm text-destructive">
              <AlertCircle aria-hidden className="h-4 w-4" /> Not saved. {editor.error}
              <Button variant="outline" size="sm" onClick={() => editor.flush()}>Try again</Button>
            </p>
          )}

          {count === 0 ? (
            <div data-wave-area className="panel mt-2 overflow-hidden">
              <WaveStage className="h-[min(38vh,300px)]" />
              <div className="px-5 pb-6 md:px-7">
                <p className="text-lg font-semibold">Pick two or three songs</p>
                <p className="mt-1 max-w-[56ch] text-sm text-muted-foreground">
                  Choose a song from your library to add it here. Then set which part of each song to use and how long they blend into each other.
                </p>
                <Button variant="outline" className="mt-4 lg:hidden" onClick={onBrowse}>Choose songs</Button>
              </div>
            </div>
          ) : (
            <>
              <Timeline
                placed={placed}
                total={total}
                activeKey={player.key}
                playhead={playhead}
                onSelect={(key) => {
                  const row = document.getElementById(`section-${key}`);
                  calmScroll(row, "center");
                  row?.querySelector<HTMLElement>('[role="slider"]')?.focus({ preventScroll: true });
                }}
              />
              <ol aria-label="Sections">
                <AnimatePresence initial={false}>
                  {placed.map((item, i) => {
                    const { track } = item;
                    const current = player.key === track.key;
                    return (
                      <motion.li
                        key={track.key}
                        id={`section-${track.key}`}
                        data-section={track.key}
                        layout="position"
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        transition={GLIDE}
                        className="groove py-3 last:border-0 last:shadow-none"
                      >
                        <SectionRow
                          item={item}
                          index={i}
                          count={count}
                          playing={current && player.playing}
                          playhead={current ? player.time : null}
                          onChange={(change) => patch(track.key, change)}
                          onMove={(by) => move(i, by)}
                          onRemove={() => setTracks((tracks) => tracks.filter((t) => t.key !== track.key))}
                          onPlay={() => onPlay(track)}
                          onSeek={(seconds) => onSeek(track, seconds)}
                          onReimport={onReimport}
                        />
                        {i < count - 1 && (
                          <CrossfadeField value={track.crossfadeSeconds} onChange={(crossfadeSeconds) => patch(track.key, { crossfadeSeconds })} />
                        )}
                      </motion.li>
                    );
                  })}
                </AnimatePresence>
              </ol>
            </>
          )}
        </div>
        {remix && <Output remix={remix} changed={changed} />}
      </motion.div>

      {count > 0 && (
        <ActionBar
          remix={remix}
          changed={changed}
          total={total}
          matchTempo={draft.matchTempo}
          blocker={blocker}
          making={making}
          onMatchTempo={(matchTempo) => setDraft((d) => ({ ...d, matchTempo }))}
          onMake={onMake}
          onCancel={onCancel}
        />
      )}
    </div>
  );
}
