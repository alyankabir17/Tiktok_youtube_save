import { useMutation, useQuery } from "@tanstack/react-query";

type Platform = "tiktok" | "youtube" | "vimeo" | "instagram";

export interface VideoInfo {
  platform: Platform;
  title: string;
  uploader: string | null;
  thumbnail: string | null;
  duration: number | null;
  viewCount: number | null;
  formats: { id: string; format: "mp4" | "mp3"; quality: string; label: string }[];
}

interface DownloadStart {
  downloadUrl: string;
  filename: string;
}

export interface DownloadProgress {
  stage: "starting" | "downloading" | "joining" | "converting";
  percent: number | null; // null while the size isn't known
  downloadedBytes: number;
  totalBytes: number | null;
  speed: number | null; // bytes per second
  eta: number | null; // seconds
}

interface User {
  id: string;
  email: string;
  username: string | null;
  remixEnabled: boolean;
}

export interface HistoryItem {
  id: string;
  platform: Platform;
  originalUrl: string;
  videoTitle: string | null;
  thumbnailUrl: string | null;
  format: "mp4" | "mp3";
  quality: string | null;
  fileSize: number | null;
  downloadedAt: string;
  downloadUrl: string | null; // while the server still has a copy
  expiresAt: string | null;
}

interface BlogPost {
  slug: string;
  title: string;
  excerpt: string;
  publishedAt: string;
  contentMarkdown: string;
}

const API_URL = String(import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const TOKEN_KEY = "videosave_token";

export const toApiUrl = (path: string) => API_URL + path;
// Every tab has its own sign-in, which ends when the tab is closed. localStorage would share it between tabs.
export const getStoredToken = () => sessionStorage.getItem(TOKEN_KEY);
export const signOut = () => sessionStorage.removeItem(TOKEN_KEY);
localStorage.removeItem(TOKEN_KEY); // left by earlier versions

/** Call the backend. An error it answers with is thrown with its own message; no answer at all is a TypeError. */
export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const response = await fetch(toApiUrl(path), {
    ...init,
    headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.message ?? `The server answered with an error (${response.status}). Try again.`);
  return body as T;
}

const post = <T,>(path: string, data: unknown) => apiRequest<T>(path, { method: "POST", body: JSON.stringify(data) });

export const getGetCurrentUserQueryKey = () => ["auth", "me"] as const;
export const getListHistoryQueryKey = () => ["history"] as const;
export const getGetDownloadStatsQueryKey = () => ["download", "stats"] as const;

export function useGetDownloadInfo() {
  return useMutation({ mutationFn: (url: string) => post<VideoInfo>("/api/download/info", { url }) });
}

/** How a running download is going. Asks again until the id is taken away. */
export function useDownloadProgress(progressId: string | null) {
  return useQuery({
    queryKey: ["download", "progress", progressId],
    queryFn: () => apiRequest<DownloadProgress>(`/api/download/progress/${progressId}`),
    enabled: !!progressId,
    refetchInterval: 700,
    gcTime: 0,
  });
}

export function useStartDownload() {
  return useMutation({
    mutationFn: (data: { url: string; format: "mp4" | "mp3"; quality: string; progressId: string }) =>
      post<DownloadStart>("/api/download/start", data),
  });
}

export function useGetDownloadStats() {
  return useQuery({
    queryKey: getGetDownloadStatsQueryKey(),
    queryFn: () => apiRequest<{ totalDownloads: number; downloadsToday: number }>("/api/download/stats"),
  });
}

async function signIn(path: string, data: object): Promise<void> {
  const { accessToken } = await post<{ accessToken: string }>(path, data);
  sessionStorage.setItem(TOKEN_KEY, accessToken);
}

export function useLogin() {
  return useMutation({ mutationFn: (data: { email: string; password: string }) => signIn("/api/auth/login", data) });
}

export function useRegister() {
  return useMutation({
    mutationFn: (data: { email: string; password: string; username?: string }) => signIn("/api/auth/register", data),
  });
}

export function useGetCurrentUser() {
  return useQuery({
    queryKey: getGetCurrentUserQueryKey(),
    queryFn: () => apiRequest<{ user: User | null }>("/api/auth/me"),
  });
}

export function useListHistory(page: number, pageSize: number, enabled: boolean) {
  return useQuery({
    queryKey: [...getListHistoryQueryKey(), page, pageSize],
    queryFn: () => apiRequest<{ items: HistoryItem[]; total: number }>(`/api/history?page=${page}&pageSize=${pageSize}`),
    enabled,
  });
}

export function useDeleteHistoryItem() {
  return useMutation({ mutationFn: (id: string) => apiRequest(`/api/history/${id}`, { method: "DELETE" }) });
}

export const BLOG_POSTS: BlogPost[] = [
  {
    slug: "download-tiktok-without-watermark",
    title: "How to Download TikTok Videos Without Watermark",
    excerpt: "A quick guide to saving TikTok clips cleanly and safely.",
    publishedAt: "2026-04-01T09:00:00.000Z",
    contentMarkdown:
      "# Download TikTok Videos Without Watermark\n\nPaste your TikTok URL, fetch info, then choose quality and format. Always respect content ownership and platform terms.",
  },
  {
    slug: "youtube-mp3-best-settings",
    title: "Best YouTube to MP3 Settings for Clear Audio",
    excerpt: "Choose bitrate and source quality that match your use case.",
    publishedAt: "2026-04-05T10:30:00.000Z",
    contentMarkdown:
      "# Best YouTube to MP3 Settings\n\nFor voice content, medium bitrate is often enough. For music, use higher quality where available.",
  },
  {
    slug: "safe-video-downloading-practices",
    title: "Safe Video Downloading Practices",
    excerpt: "Avoid malware and stay compliant while downloading media.",
    publishedAt: "2026-04-09T08:15:00.000Z",
    contentMarkdown:
      "# Safe Downloading\n\nUse trusted tools, verify sources, and only download content you are permitted to use.",
  },
];
