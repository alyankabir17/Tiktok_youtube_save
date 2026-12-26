import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "wouter";
import { toast } from "sonner";
import { useGetCurrentUser } from "@workspace/api-client-react";
import { ConfirmDelete } from "@/components/common/ConfirmDelete";
import { Segmented } from "@/components/common/Segmented";
import { Editor } from "@/components/remix/Editor";
import { ImportDialog } from "@/components/remix/ImportDialog";
import { Library } from "@/components/remix/Library";
import { RemixList } from "@/components/remix/RemixList";
import { WaveStage } from "@/components/three/WaveStage";
import { Seo } from "@/components/seo/Seo";
import { Button } from "@/components/ui/button";
import { errorText, isRendering, mediaUrl, useRemixActions, useRemixes, useSongs, type Remix, type Song } from "@/lib/remix/api";
import { MAX_SECTIONS, needsMaking, newKey, tidy, type DraftTrack } from "@/lib/remix/draft";
import { FILE_TYPES, useFiles } from "@/lib/remix/useFiles";
import { usePlayer } from "@/lib/remix/usePlayer";
import { useRemixEditor } from "@/lib/remix/useRemixEditor";
import { cn } from "@/lib/utils";

function Message({ title, children, action }: { title: string; children: string; action?: React.ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 md:px-6 md:py-10">
      <div className="panel max-w-2xl p-6 md:p-8">
        <h1 className="text-xl font-bold">{title}</h1>
        <p className="mt-2 max-w-[60ch] text-muted-foreground">{children}</p>
        {action && <div className="mt-6">{action}</div>}
      </div>
    </div>
  );
}

export default function RemixPage() {
  const me = useGetCurrentUser();
  const seo = <Seo title="Remix — VideoSave" description="Join your own songs into a remix." />;

  if (me.isLoading) {
    return (
      <div role="status" aria-label="Loading" className="grid flex-1 gap-6 p-6 lg:grid-cols-[340px_1fr]">
        <div className="placeholder-pulse h-64 rounded-xl" />
        <div className="placeholder-pulse h-64 rounded-xl" />
      </div>
    );
  }
  if (me.isError) {
    return (
      <Message title="The Remix screen can't load" action={<Button onClick={() => me.refetch()}>Try again</Button>}>
        {errorText(me.error)}
      </Message>
    );
  }
  if (!me.data?.user) {
    return (
      <>
        {seo}
        <Intro />
      </>
    );
  }
  if (!me.data.user.remixEnabled) {
    return (
      <Message title="Remix is off for this account" action={<Button asChild variant="outline"><Link href="/">Back to downloads</Link></Button>}>
        Only the owner's account can use it. If that's you, add this account's email to REMIX_OWNER_EMAILS in backend/.env and restart the backend.
      </Message>
    );
  }
  return <>{seo}<Studio /></>;
}

const PARTS = [
  ["Bring your songs in", "From your YouTube channel, or from files on this laptop. They are never uploaded anywhere."],
  ["Choose and blend", "Take the best part of each song and set how long one fades into the next. Loudness is matched for you."],
  ["Make one file", "A 1080p video or a 320 kbps MP3 to download and keep."],
];

/** What visitors see before signing in. */
function Intro() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 md:px-6 md:py-10">
      <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-5">
        <div>
          <h1 className="text-[32px] font-bold leading-[1.18] md:text-[44px] md:leading-[1.1]">Join your songs into one remix.</h1>
          <p className="mt-3 max-w-[58ch] text-muted-foreground md:text-lg">
            Remix is for the owner of this VideoSave. Sign in with the owner's account to open it.
          </p>
        </div>
        <Button asChild size="lg"><Link href="/auth/login?next=/remix">Sign in to Remix</Link></Button>
      </div>
      <div data-wave-area className="panel mt-7 overflow-hidden">
        <WaveStage className="h-[220px] md:h-[300px]" />
        <ul className="grid border-t md:grid-cols-3">
          {PARTS.map(([title, body]) => (
            <li key={title} className="p-5 max-md:not-last:border-b md:p-6 md:not-last:border-r">
              <h2 className="font-semibold">{title}</h2>
              <p className="mt-1.5 text-muted-foreground">{body}</p>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

type Deleting = { kind: "song"; item: Song } | { kind: "remix"; item: Remix };

function Studio() {
  const songsQuery = useSongs(true);
  const remixesQuery = useRemixes(true);
  const actions = useRemixActions();
  const songList = songsQuery.data ?? [];
  const remixes = remixesQuery.data ?? [];
  const songs = useMemo(() => new Map((songsQuery.data ?? []).map((s) => [s.id, s])), [songsQuery.data]);

  const [side, setSide] = useState<"songs" | "remixes">("songs");
  const [pane, setPane] = useState<"library" | "remix">("library"); // small screens show one at a time
  const [importing, setImporting] = useState(false);
  const [deleting, setDeleting] = useState<Deleting | null>(null);
  const [making, setMaking] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const files = useFiles((message) => toast.error(message));
  const picker = useRef<HTMLInputElement>(null); // for choosing the file of an expired song again
  const replacing = useRef<Song | null>(null);

  const editor = useRemixEditor(actions.save, (id) => isRendering(remixes.find((r) => r.id === id)));
  const remix = remixes.find((r) => r.id === editor.id) ?? null;
  const locked = isRendering(remix);
  const player = usePlayer(() => {
    toast.error("This song could not be played. Its file may have been deleted; import it again.");
    songsQuery.refetch();
  });

  // The open remix is kept in the address, so reloading the page brings it back
  const [restoring, setRestoring] = useState(() => new URLSearchParams(window.location.search).get("open"));
  useEffect(() => {
    if (!restoring || !remixesQuery.data) return;
    const saved = remixesQuery.data.find((r) => r.id === restoring);
    if (saved) {
      void editor.open(saved);
      setPane("remix");
    }
    setRestoring(null);
  }, [restoring, remixesQuery.data]);
  useEffect(() => {
    if (!restoring) window.history.replaceState(window.history.state, "", editor.id ? `/remix?open=${editor.id}` : "/remix");
  }, [restoring, editor.id]);

  const clipOf = (track: DraftTrack) => ({
    key: track.key,
    url: mediaUrl(songs.get(track.songId)?.mediaUrl ?? ""),
    start: track.startSeconds,
    end: track.endSeconds,
  });

  // Keep the player inside the section while it is being trimmed, and stop it when the section goes
  const playingTrack = editor.draft.tracks.find((t) => t.key === player.state.key);
  useEffect(() => {
    if (!player.state.key) return;
    if (!playingTrack) player.stop();
    else if (songs.get(playingTrack.songId)?.mediaUrl) player.cue(clipOf(playingTrack));
  }, [playingTrack?.key, playingTrack?.startSeconds, playingTrack?.endSeconds]);

  const add = (song: Song) => {
    if (locked) return void toast.error("This remix is being made. Cancel it or start a new one to add songs.");
    if (editor.draft.tracks.length >= MAX_SECTIONS) return;
    const track = { key: newKey(), songId: song.id, startSeconds: 0, endSeconds: song.durationSeconds ?? 0, crossfadeSeconds: 4, gainDb: 0 };
    editor.setDraft((d) => ({ ...d, tracks: tidy([...d.tracks, track], songs) }));
    if (window.innerWidth < 1024) toast.success(`Added “${song.title}”.`);
  };

  const openRemix = async (next: Remix | null) => {
    if (!(await editor.open(next))) return void toast.error("The remix you have open could not be saved, so it stays open.");
    player.stop();
    setPane(next ? "remix" : "library");
    if (!next) setSide("songs");
  };

  const make = async () => {
    if (making || locked || editor.draft.tracks.length < 2) return;
    if (remix?.mediaUrl && !needsMaking(remix, editor.draft)) return; // already made
    setMaking(true);
    try {
      if (await editor.flush()) {
        player.stop();
        await actions.render(editor.idNow()!);
      }
    } catch (e) {
      toast.error(errorText(e));
    } finally {
      setMaking(false);
    }
  };

  const cancel = async () => {
    try {
      if (remix) await actions.cancel(remix.id);
    } catch (e) {
      toast.error(errorText(e));
    }
  };

  const retry = (song: Song) => {
    if (!song.youtubeId) {
      replacing.current = song;
      return picker.current?.click();
    }
    actions.retrySong.mutate(song.id, { onError: (e) => toast.error(errorText(e)) });
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      if (deleting.kind === "song") await actions.deleteSong.mutateAsync(deleting.item.id);
      else {
        await actions.deleteRemix(deleting.item.id);
        if (deleting.item.id === editor.id) {
          player.stop();
          await editor.open(null, { discard: true });
        }
      }
      toast.success(`Deleted “${deleting.item.title}”.`);
    } catch (e) {
      toast.error(errorText(e));
    }
  };

  // Shortcuts. The ref keeps one listener while always using the newest values.
  const onKey = useRef<(e: KeyboardEvent) => void>(() => {});
  onKey.current = (e) => {
    const target = e.target as HTMLElement;
    if (importing || deleting || target.closest('[role="dialog"], [role="alertdialog"]')) return;
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      (document.activeElement as HTMLElement | null)?.blur(); // applies a time that is still being typed
      return void setTimeout(make);
    }
    const tracks = editor.draft.tracks;
    const key = target.closest<HTMLElement>("[data-section]")?.dataset.section ?? player.state.key ?? tracks[0]?.key;
    const index = tracks.findIndex((t) => t.key === key);
    const track = tracks[index];

    if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown") && track && !locked) {
      const to = index + (e.key === "ArrowUp" ? -1 : 1);
      if (to < 0 || to >= tracks.length) return;
      e.preventDefault();
      return editor.setDraft((d) => {
        const next = [...d.tracks];
        next.splice(to, 0, ...next.splice(index, 1));
        return { ...d, tracks: tidy(next, songs) };
      });
    }
    if (e.ctrlKey || e.metaKey || e.altKey || target.closest("input, textarea, select, audio, video")) return;
    if (e.key === "/") {
      e.preventDefault();
      setSide("songs");
      setPane("library");
      setTimeout(() => searchRef.current?.focus());
    } else if (e.key === " " && track && !target.closest("button, a")) {
      e.preventDefault();
      if (songs.get(track.songId)?.mediaUrl) player.toggle(clipOf(track));
    } else if ((e.key === "[" || e.key === "]") && !locked) {
      const current = tracks.find((t) => t.key === player.state.key);
      if (!current) return;
      const change = e.key === "[" ? { startSeconds: player.state.time } : { endSeconds: player.state.time };
      editor.setDraft((d) => ({ ...d, tracks: tidy(d.tracks.map((t) => (t.key === current.key ? { ...t, ...change } : t)), songs) }));
    }
  };
  useEffect(() => {
    const listen = (e: KeyboardEvent) => onKey.current(e);
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, []);

  const failed = songsQuery.error ?? remixesQuery.error;
  if (failed && (!songsQuery.data || !remixesQuery.data)) {
    return (
      <Message title="Your songs could not be loaded" action={<Button onClick={() => { songsQuery.refetch(); remixesQuery.refetch(); }}>Try again</Button>}>
        {errorText(failed)}
      </Message>
    );
  }

  return (
    <div className="flex h-[calc(100dvh-57px)] flex-col">
      <div className="border-b bg-card p-2 lg:hidden">
        <Segmented className="flex" id="remix-pane" label="Show" value={pane} onChange={setPane} options={{ library: "Library", remix: `Remix (${editor.draft.tracks.length})` }} />
      </div>
      <div className="grid min-h-0 flex-1 lg:grid-cols-[340px_minmax(0,1fr)] xl:grid-cols-[380px_minmax(0,1fr)]">
        <section aria-label="Library" className={cn("min-h-0 min-w-0 flex-col bg-card lg:relative lg:z-10 lg:flex lg:shadow-[1px_0_0_hsl(180_12%_80%),6px_0_16px_-8px_rgb(18_33_31/0.25)]", pane === "library" ? "flex" : "hidden")}>
          <div className="px-3 pt-3">
            <Segmented className="flex" id="remix-side" label="Library" value={side} onChange={setSide} options={{ songs: "Songs", remixes: "Remixes" }} />
          </div>
          {side === "songs" ? (
            <Library
              songs={songList}
              copies={files.copies}
              loading={songsQuery.isLoading}
              full={editor.draft.tracks.length >= MAX_SECTIONS}
              searchRef={searchRef}
              onImport={() => setImporting(true)}
              onAdd={add}
              onRetry={retry}
              onDelete={(item) => setDeleting({ kind: "song", item })}
            />
          ) : (
            <RemixList
              remixes={remixes}
              loading={remixesQuery.isLoading}
              currentId={editor.id}
              onOpen={openRemix}
              onDelete={(item) => setDeleting({ kind: "remix", item })}
            />
          )}
        </section>
        <section aria-label="Remix editor" className={cn("min-h-0 min-w-0 flex-col lg:flex", pane === "remix" ? "flex" : "hidden")}>
          {restoring ? (
            <div role="status" aria-label="Opening your remix" className="p-6"><div className="placeholder-pulse h-40 rounded-md" /></div>
          ) : <Editor
            editor={editor}
            remix={remix}
            songs={songs}
            player={player.state}
            making={making}
            onPlay={(track) => player.toggle(clipOf(track))}
            onSeek={(track, seconds) => songs.get(track.songId)?.mediaUrl && player.cue(clipOf(track), seconds)}
            onMake={make}
            onCancel={cancel}
            onReimport={retry}
            onBrowse={() => setPane("library")}
          />}
        </section>
      </div>

      <ImportDialog open={importing} onOpenChange={setImporting} actions={actions} files={files} />
      <input
        ref={picker}
        type="file"
        accept={FILE_TYPES.join()}
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file && replacing.current) files.add([file], replacing.current.id);
          e.target.value = "";
        }}
      />
      <ConfirmDelete
        open={!!deleting}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete “${deleting?.item.title ?? ""}”?`}
        action={deleting?.kind === "song" ? "Delete song" : "Delete remix"}
        onConfirm={confirmDelete}
      >
        {deleting?.kind === "song" && !deleting.item.youtubeId
          ? "The copy in this app is deleted. Your original file isn't touched."
          : deleting?.kind === "song"
          ? "The copy on this computer is deleted. The video on YouTube isn't touched, so you can import it again."
          : "The remix and its finished file are deleted from this app. Copies you've downloaded stay where they are."}
      </ConfirmDelete>
    </div>
  );
}
