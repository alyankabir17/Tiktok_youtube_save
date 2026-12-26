import { useCallback, useEffect, useRef, useState } from "react";

export interface PlayerState {
  key: string | null;
  playing: boolean;
  time: number; // position in the song, in seconds
}

interface Clip {
  key: string;
  url: string;
  start: number;
  end: number;
}

/** One shared player: starting a section stops the one before it. */
export function usePlayer(onError: () => void) {
  const audio = useRef<HTMLAudioElement | null>(null);
  const clip = useRef<Clip | null>(null);
  const [state, setState] = useState<PlayerState>({ key: null, playing: false, time: 0 });
  const failed = useRef(onError);
  failed.current = onError;

  useEffect(() => {
    const el = new Audio();
    el.preload = "auto";
    audio.current = el;
    let frame = 0;
    const tick = () => {
      const current = clip.current;
      if (current && el.currentTime >= current.end) {
        el.pause();
        el.currentTime = current.start;
      }
      setState((s) => ({ ...s, time: el.currentTime }));
      if (!el.paused) frame = requestAnimationFrame(tick);
    };
    const started = () => {
      setState((s) => ({ ...s, playing: true }));
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(tick);
    };
    const paused = () => setState((s) => ({ ...s, playing: false, time: el.currentTime }));
    const error = () => {
      if (!clip.current) return;
      setState({ key: null, playing: false, time: 0 });
      failed.current();
    };
    el.addEventListener("play", started);
    el.addEventListener("pause", paused);
    el.addEventListener("error", error);
    return () => {
      cancelAnimationFrame(frame);
      clip.current = null;
      el.pause();
      el.removeAttribute("src");
      el.load();
    };
  }, []);

  /** Load a section without playing it, optionally at a position. */
  const cue = useCallback((next: Clip, at?: number) => {
    const el = audio.current!;
    const changed = clip.current?.url !== next.url;
    const moved = clip.current?.key !== next.key;
    clip.current = next;
    if (changed) el.src = next.url;
    if (at !== undefined || moved || changed) el.currentTime = at ?? next.start;
    setState((s) => ({ ...s, key: next.key, time: at ?? (moved || changed ? next.start : s.time) }));
  }, []);

  const toggle = useCallback(
    (next: Clip) => {
      const el = audio.current!;
      if (clip.current?.key === next.key && !el.paused) return el.pause();
      cue(next);
      if (el.currentTime < next.start || el.currentTime >= next.end - 0.05) el.currentTime = next.start;
      // An interrupted play() is normal when switching quickly; real failures fire "error"
      el.play().catch(() => {});
    },
    [cue],
  );

  const stop = useCallback(() => {
    clip.current = null;
    audio.current?.pause();
    setState({ key: null, playing: false, time: 0 });
  }, []);

  return { state, cue, toggle, stop };
}
