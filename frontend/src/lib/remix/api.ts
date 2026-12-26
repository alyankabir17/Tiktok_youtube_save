import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, getStoredToken, toApiUrl } from "@workspace/api-client-react";

type SongStatus = "queued" | "downloading" | "analyzing" | "ready" | "failed" | "expired";
type RemixStatus = "draft" | "queued" | "rendering" | "ready" | "failed";

export interface FoundSong {
  youtubeId: string;
  title: string;
  channel: string | null;
  durationSeconds: number | null;
  inLibrary: boolean;
}

export interface Song extends Omit<FoundSong, "inLibrary" | "youtubeId"> {
  id: string;
  youtubeId: string | null; // empty when the song came from a file on this computer
  status: SongStatus;
  progress: number | null;
  error: string | null;
  fileSize: number | null;
  bpm: number | null;
  waveform: number[] | null;
  mediaUrl: string | null;
  expiresAt: string | null;
}

export interface Track {
  songId: string;
  startSeconds: number;
  endSeconds: number;
  crossfadeSeconds: number;
  gainDb: number;
}

export interface RemixInput {
  title: string;
  outputFormat: "mp4" | "mp3";
  matchTempo: boolean;
  tracks: Track[];
}

export interface Remix extends RemixInput {
  id: string;
  status: RemixStatus;
  progress: number | null;
  error: string | null;
  needsRender: boolean;
  outputSize: number | null;
  outputDuration: number | null;
  updatedAt: string;
  mediaFormat: "mp4" | "mp3" | null; // of the finished file
  mediaUrl: string | null;
  expiresAt: string | null;
}

export const SONGS = ["remix", "songs"] as const;
const REMIXES = ["remix", "remixes"] as const;

export const isImporting = (s: Song) => s.status === "queued" || s.status === "downloading" || s.status === "analyzing";
export const isRendering = (r?: Remix | null) => r?.status === "queued" || r?.status === "rendering";
export const mediaUrl = (path: string, download = false) => toApiUrl(path) + (download ? "?download=true" : "");

const send = <T,>(method: string, path: string, body?: unknown) =>
  apiRequest<T>(`/api/remix${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export function errorText(error: unknown): string {
  if (error instanceof TypeError) return "The server can't be reached. Check that the backend is running.";
  return error instanceof Error ? error.message : "Something went wrong. Try again.";
}

/** Copy a file into the app on this computer. Uses XHR because fetch can't report upload progress. */
export function sendFile(file: File, songId: string | null, onProgress: (percent: number) => void): Promise<Song> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    const path = songId ? `/songs/${songId}/file` : "/songs/file";
    request.open(songId ? "PUT" : "POST", toApiUrl(`/api/remix${path}?name=${encodeURIComponent(file.name)}`));
    request.setRequestHeader("Content-Type", "application/octet-stream");
    const token = getStoredToken();
    if (token) request.setRequestHeader("Authorization", `Bearer ${token}`);
    request.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    request.onerror = () => reject(new Error("The file could not be copied. Check that the backend is running."));
    request.onload = () => {
      let body: unknown = null;
      try {
        body = JSON.parse(request.responseText);
      } catch {
        // handled by the status below
      }
      if (request.status < 300 && body) resolve(body as Song);
      else reject(new Error((body as { message?: string } | null)?.message ?? "The file could not be added. Try again."));
    };
    request.send(file);
  });
}

export function useSongs(enabled: boolean) {
  return useQuery({
    queryKey: SONGS,
    queryFn: () => send<Song[]>("GET", "/songs"),
    enabled,
    refetchInterval: (q) => (q.state.data?.some(isImporting) ? 1500 : false),
  });
}

export function useRemixes(enabled: boolean) {
  return useQuery({
    queryKey: REMIXES,
    queryFn: () => send<Remix[]>("GET", "/remixes"),
    enabled,
    refetchInterval: (q) => (q.state.data?.some(isRendering) ? 1000 : false),
  });
}

/** Every action that changes the library or remixes, with the lists kept up to date. */
export function useRemixActions() {
  const client = useQueryClient();
  const songsChanged = () => client.invalidateQueries({ queryKey: SONGS });
  const store = (remix: Remix) => {
    client.setQueryData<Remix[]>(REMIXES, (all = []) => [remix, ...all.filter((r) => r.id !== remix.id)]);
    return remix;
  };
  return {
    scan: useMutation({ mutationFn: (source: string) => send<FoundSong[]>("POST", "/scan", { source }) }),
    importSongs: useMutation({
      mutationFn: (songs: FoundSong[]) => send<Song[]>("POST", "/songs", { songs }),
      onSuccess: songsChanged,
    }),
    retrySong: useMutation({ mutationFn: (id: string) => send<Song>("POST", `/songs/${id}/retry`), onSuccess: songsChanged }),
    deleteSong: useMutation({ mutationFn: (id: string) => send("DELETE", `/songs/${id}`), onSuccess: songsChanged }),
    save: async (id: string | null, body: RemixInput) =>
      store(await send<Remix>(id ? "PUT" : "POST", id ? `/remixes/${id}` : "/remixes", body)),
    render: async (id: string) => store(await send<Remix>("POST", `/remixes/${id}/render`)),
    cancel: async (id: string) => store(await send<Remix>("POST", `/remixes/${id}/cancel`)),
    deleteRemix: async (id: string) => {
      await send("DELETE", `/remixes/${id}`);
      client.setQueryData<Remix[]>(REMIXES, (all = []) => all.filter((r) => r.id !== id));
    },
  };
}
