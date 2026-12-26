import { useCallback, useEffect, useRef, useState } from "react";
import { errorText, type Remix, type RemixInput } from "./api";
import { emptyDraft, newKey, toInput, type Draft } from "./draft";

const SAVE_DELAY = 700;
const fingerprint = (draft: Draft) => JSON.stringify(toInput(draft));

/** The remix being edited. Changes save by themselves shortly after the last edit. */
export function useRemixEditor(save: (id: string | null, body: RemixInput) => Promise<Remix>, locked: (id: string) => boolean) {
  const [id, setId] = useState<string | null>(null);
  const [draft, setDraftState] = useState<Draft>(emptyDraft);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Refs hold the newest values, because a save can finish after further edits
  const now = useRef({ id, draft, saved: fingerprint(draft) });
  const running = useRef<Promise<boolean> | null>(null);
  const saveRef = useRef(save);
  saveRef.current = save;

  const isDirty = () => {
    const { id, draft, saved } = now.current;
    if (!id && draft.tracks.length === 0) return false; // nothing worth keeping yet
    return fingerprint(draft) !== saved || !id;
  };

  const flush = useCallback(async (): Promise<boolean> => {
    if (running.current) await running.current;
    if (!isDirty()) return true;
    const job = (async () => {
      setSaving(true);
      try {
        const sent = now.current.draft;
        const remix = await saveRef.current(now.current.id, toInput(sent));
        now.current.id = remix.id;
        now.current.saved = fingerprint(sent);
        setId(remix.id);
        setError(null);
        return true;
      } catch (e) {
        setError(errorText(e));
        return false;
      } finally {
        setSaving(false);
        running.current = null;
      }
    })();
    running.current = job;
    return (await job) && (isDirty() ? flush() : true);
  }, []);

  const setDraft = useCallback((change: (draft: Draft) => Draft) => {
    now.current.draft = change(now.current.draft);
    setDraftState(now.current.draft);
  }, []);

  /** Switch to another remix, or a new one. Stays put if the current one can't be saved. */
  const open = useCallback(
    async (remix: Remix | null, { discard = false } = {}) => {
      if (!discard && !(await flush())) return false;
      const draft: Draft = remix
        ? {
            title: remix.title,
            outputFormat: remix.outputFormat,
            matchTempo: remix.matchTempo,
            tracks: remix.tracks.map(({ songId, startSeconds, endSeconds, crossfadeSeconds, gainDb }) => ({
              key: newKey(), songId, startSeconds, endSeconds, crossfadeSeconds, gainDb,
            })),
          }
        : emptyDraft();
      now.current = { id: remix?.id ?? null, draft, saved: fingerprint(draft) };
      setId(now.current.id);
      setDraftState(draft);
      setError(null);
      return true;
    },
    [flush],
  );

  const isLocked = id ? locked(id) : false;
  useEffect(() => {
    if (isLocked || !isDirty()) return;
    const timer = setTimeout(flush, SAVE_DELAY);
    return () => clearTimeout(timer);
  }, [draft, flush, isLocked]);

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (isDirty()) e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      void flush(); // leaving for another page of the app
    };
  }, [flush]);

  /** The id right after a save, before the next render */
  const idNow = () => now.current.id;

  return { id, idNow, draft, setDraft, open, flush, saving, dirty: isDirty(), error };
}
