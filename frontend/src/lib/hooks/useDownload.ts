import { useState } from "react";
import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";
import {
  useGetDownloadInfo,
  useStartDownload,
  useDownloadProgress,
  getListHistoryQueryKey,
  getGetDownloadStatsQueryKey,
} from "@workspace/api-client-react";
import type { VideoInfo } from "@workspace/api-client-react";
import { errorText } from "@/lib/remix/api";
import { detectPlatform, PLATFORM_NAMES, type Platform } from "@/lib/utils/url-validator";

/** A random id. crypto.randomUUID only exists on https and localhost, not when opened from a phone at home. */
function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
}

export type DownloadStatus = "idle" | "fetching_info" | "ready" | "downloading" | "done" | "error";

export function useDownload(expectedPlatform: Platform) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<DownloadStatus>("idle");
  const [videoInfo, setVideoInfo] = useState<VideoInfo | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [progressId, setProgressId] = useState<string | null>(null);
  const progress = useDownloadProgress(progressId);

  const infoMutation = useGetDownloadInfo();
  const startMutation = useStartDownload();

  const fetchInfo = async (url: string) => {
    const platform = detectPlatform(url);
    if (!platform) return setError("Paste a link from TikTok, YouTube, Instagram or Vimeo.");
    if (platform !== expectedPlatform) return setError(`That looks like a ${PLATFORM_NAMES[platform]} link.`);
    setError(null);
    setStatus("fetching_info");
    try {
      setVideoInfo(await infoMutation.mutateAsync(url.trim()));
      setStatus("ready");
    } catch (e) {
      setError(errorText(e));
      setStatus("error");
    }
  };

  const startDownload = async (url: string, format: "mp4" | "mp3", quality: string) => {
    const id = newId();
    setError(null);
    setStatus("downloading");
    setProgressId(id);
    try {
      const file = await startMutation.mutateAsync({ url, format, quality, progressId: id });
      const link = document.createElement("a");
      link.href = file.downloadUrl;
      link.download = file.filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setStatus("done");
      toast.success("Download started.", { description: file.filename });
      queryClient.invalidateQueries({ queryKey: getListHistoryQueryKey() });
      queryClient.invalidateQueries({ queryKey: getGetDownloadStatsQueryKey() });
    } catch (e) {
      setError(errorText(e));
      setStatus("error");
    } finally {
      setProgressId(null);
    }
  };

  return {
    status,
    videoInfo,
    progress: progress.data ?? null,
    error,
    fetchInfo,
    startDownload,
    isFetchingInfo: infoMutation.isPending,
  };
}
