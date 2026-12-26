import { useEffect, useMemo, useState } from "react";
import { Download, Film, Music } from "lucide-react";
import { Segmented } from "@/components/common/Segmented";
import { DrawnCheck } from "@/components/common/DrawnCheck";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { DownloadProgress, VideoInfo } from "@workspace/api-client-react";
import type { DownloadStatus } from "@/lib/hooks/useDownload";
import { formatDuration, formatNumber } from "@/lib/utils/format";
import { DownloadStatusBar } from "./DownloadStatusBar";

interface Props {
  info: VideoInfo;
  status: DownloadStatus;
  progress: DownloadProgress | null;
  format: "mp4" | "mp3";
  onFormat: (format: "mp4" | "mp3") => void;
  onDownload: (quality: string) => void;
}

export function VideoCard({ info, status, progress, format, onFormat, onDownload }: Props) {
  const filtered = useMemo(
    () => (info.formats || []).filter((f) => f.format === format),
    [info.formats, format],
  );
  const [quality, setQuality] = useState<string>(() => {
    const list = (info.formats || []).filter((f) => f.format === "mp4");
    return list.find((f) => f.quality === "1080p")?.quality ||
           list.find((f) => f.quality === "720p")?.quality ||
           list[0]?.quality || "";
  });

  // Sync quality whenever video info or format changes
  useEffect(() => {
    const list = (info.formats || []).filter((f) => f.format === format);
    if (list.length > 0) {
      const topQuality =
        list.find((f) => f.quality === "1080p")?.quality ||
        list.find((f) => f.quality === "720p")?.quality ||
        list.find((f) => f.quality === "320")?.quality ||
        list[0].quality;
      setQuality(topQuality);
    }
  }, [info, format]);

  const isDownloading = status === "downloading";
  const isDone = status === "done";

  return (
    <div className="grid gap-6 md:grid-cols-[300px_1fr]">
      <div className="well relative aspect-video overflow-hidden rounded-xl md:self-start">
        {info.thumbnail ? (
          <img src={info.thumbnail} alt="" className="h-full w-full object-cover" />
        ) : (
          <div className="grid h-full place-items-center text-muted-foreground">
            <Film className="h-8 w-8" aria-hidden />
          </div>
        )}
        {info.duration ? (
          <span className="absolute bottom-2 right-2 rounded-sm bg-foreground px-1.5 py-0.5 text-xs tabular-nums text-background">
            {formatDuration(info.duration)}
          </span>
        ) : null}
      </div>

      <div className="min-w-0">
        <h2 dir="auto" className="line-clamp-2 text-xl font-bold leading-snug">{info.title}</h2>
        <p className="mt-1 flex flex-wrap gap-x-4 text-sm text-muted-foreground">
          {info.uploader && <span dir="auto">{info.uploader}</span>}
          {info.viewCount ? <span className="tabular-nums">{formatNumber(info.viewCount)} views</span> : null}
        </p>

        <Segmented
          id="format-choice"
          label="Format"
          value={format}
          onChange={onFormat}
          disabled={isDownloading}
          className="mt-5"
          options={{ mp4: <><Film aria-hidden /> Video (MP4)</>, mp3: <><Music aria-hidden /> Audio (MP3)</> }}
        />

        <div className="mt-4 flex flex-col gap-3 sm:flex-row">
          <Select value={quality} onValueChange={setQuality} disabled={isDownloading}>
            <SelectTrigger aria-label="Quality" className="h-12 sm:max-w-xs">
              <SelectValue placeholder="Choose quality" />
            </SelectTrigger>
            <SelectContent>
              {filtered.map((f) => (
                <SelectItem key={f.id} value={f.quality}>
                  {f.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button size="lg" onClick={() => onDownload(quality)} disabled={isDownloading || !quality} className="sm:min-w-44">
            {isDone ? <DrawnCheck /> : <Download />}
            {isDownloading ? "Downloading…" : isDone ? "Download again" : "Download"}
          </Button>
        </div>

        {isDownloading && <DownloadStatusBar progress={progress} />}
        {isDone && <p className="mt-4 text-sm font-medium text-primary">Your browser is saving the file now.</p>}
      </div>
    </div>
  );
}
