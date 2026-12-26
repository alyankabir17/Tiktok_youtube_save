import type { Remix, RemixInput, Song, Track } from "./api";

export interface DraftTrack extends Track {
  key: string; // stable while editing, so rows can glide when they move
}
export interface Draft extends Omit<RemixInput, "tracks"> {
  tracks: DraftTrack[];
}

export const MIN_SECTION = 2;
export const MAX_CROSSFADE = 15;
export const MAX_SECTIONS = 10;
const MAX_TEMPO_CHANGE = 0.12; // same limit as the backend

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));
const round = (value: number) => Math.round(value * 10) / 10;
let counter = 0;
export const newKey = () => `t${++counter}`;

export function emptyDraft(): Draft {
  const day = new Date().toLocaleDateString(undefined, { day: "numeric", month: "long" });
  return { title: `Remix, ${day}`, outputFormat: "mp4", matchTempo: false, tracks: [] };
}

export function toInput(draft: Draft): RemixInput {
  return {
    title: draft.title.trim() || "Untitled remix",
    outputFormat: draft.outputFormat,
    matchTempo: draft.matchTempo,
    tracks: draft.tracks.map(({ key: _key, ...track }) => track),
  };
}

/** Whether the finished file is out of date. A new title alone doesn't change the file. */
export function needsMaking(remix: Remix, draft: Draft): boolean {
  const sound = (r: RemixInput) =>
    JSON.stringify([r.outputFormat, r.matchTempo, r.tracks.map((t) => [t.songId, t.startSeconds, t.endSeconds, t.crossfadeSeconds, t.gainDb])]);
  return remix.needsRender || sound(remix) !== sound(draft);
}

/** Keep every section inside its song and every crossfade short enough, so a draft can always be saved. */
export function tidy(tracks: DraftTrack[], songs: Map<string, Song>): DraftTrack[] {
  const sized = tracks.map((t) => {
    const limit = songs.get(t.songId)?.durationSeconds ?? t.endSeconds;
    const startSeconds = clamp(round(t.startSeconds), 0, Math.max(0, limit - MIN_SECTION));
    const endSeconds = clamp(round(t.endSeconds), Math.min(limit, startSeconds + MIN_SECTION), limit);
    return { ...t, startSeconds, endSeconds };
  });
  let fadeIn = 0;
  return sized.map((t, i) => {
    const next = sized[i + 1];
    const room = (s: DraftTrack) => 0.8 * (s.endSeconds - s.startSeconds);
    const most = next ? Math.max(0, Math.floor(Math.min(MAX_CROSSFADE, room(t) - fadeIn, room(next)) * 10) / 10) : MAX_CROSSFADE;
    const crossfadeSeconds = clamp(round(t.crossfadeSeconds), 0, most);
    fadeIn = next ? crossfadeSeconds : 0;
    return { ...t, crossfadeSeconds };
  });
}

function tempoRate(bpm: number | null | undefined, target: number | null | undefined): number {
  if (!bpm || !target) return 1;
  const rate = [target / bpm, (target / bpm) * 2, target / bpm / 2].reduce((a, b) =>
    Math.abs(b - 1) < Math.abs(a - 1) ? b : a,
  );
  return Math.abs(rate - 1) <= MAX_TEMPO_CHANGE ? rate : 1;
}

export interface Placed {
  track: DraftTrack;
  song?: Song;
  rate: number;
  from: number; // where it starts in the remix, in seconds
  length: number;
  fadeIn: number;
  fadeOut: number;
}

/** Where each section lands in the finished remix. */
export function place(draft: Draft, songs: Map<string, Song>): { placed: Placed[]; total: number } {
  const target = draft.matchTempo ? draft.tracks.map((t) => songs.get(t.songId)?.bpm).find(Boolean) : null;
  let at = 0;
  let fadeIn = 0;
  const placed = draft.tracks.map((track, i) => {
    const song = songs.get(track.songId);
    const rate = target ? tempoRate(song?.bpm, target) : 1;
    const length = (track.endSeconds - track.startSeconds) / rate;
    const fadeOut = i < draft.tracks.length - 1 ? track.crossfadeSeconds : 0;
    const item = { track, song, rate, from: at, length, fadeIn, fadeOut };
    at += length - fadeOut;
    fadeIn = fadeOut;
    return item;
  });
  return { placed, total: at };
}

export function formatTime(seconds: number, tenths = false): string {
  const value = tenths ? Math.round(seconds * 10) / 10 : Math.round(seconds);
  const minutes = Math.floor(value / 60);
  const rest = value - minutes * 60;
  return `${minutes}:${tenths ? rest.toFixed(1).padStart(4, "0") : String(rest).padStart(2, "0")}`;
}

/** Reads "1:05.5", "65.5" or "65". */
export function parseTime(text: string): number | null {
  const match = /^\s*(?:(\d+):)?(\d+(?:\.\d+)?)\s*$/.exec(text);
  return match ? Number(match[1] ?? 0) * 60 + Number(match[2]) : null;
}

export function deadline(iso: string): string {
  const date = new Date(iso);
  const days = Math.round((new Date(date).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 86_400_000);
  const time = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  const day = days <= 0 ? "today" : days === 1 ? "tomorrow" : `on ${date.toLocaleDateString(undefined, { day: "numeric", month: "long" })}`;
  return `${time} ${day}`;
}
