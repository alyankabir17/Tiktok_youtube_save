import type { DownloadProgress } from "@workspace/api-client-react";
import { WorkingBar } from "@/components/common/WorkingBar";
import { formatBytes } from "@/lib/utils/format";

const STAGES = {
  starting: ["Getting ready", "Asking the site for the video. This usually takes a few seconds."],
  downloading: ["Downloading", ""],
  joining: ["Joining picture and sound", "The download is finished. This is the last step."],
  converting: ["Converting the sound", "The download is finished. This is the last step."],
} as const;

function timeLeft(seconds: number): string {
  if (seconds < 60) return `${Math.max(1, seconds)} s left`;
  return `about ${Math.round(seconds / 60)} min left`;
}

/** The real state of the download. Without a known size the bar only shows that work is going on. */
export function DownloadStatusBar({ progress }: { progress: DownloadProgress | null }) {
  const stage = progress?.stage ?? "starting";
  const [title, note] = STAGES[stage];
  const percent = stage === "downloading" ? (progress?.percent ?? null) : null;
  return (
    // The numbers change all the time, so only the stage is read out
    <div aria-live="off" className="mt-5 text-sm">
      <div className="mb-2 flex items-baseline justify-between gap-4">
        <p role="status" className="font-semibold">{title}</p>
        {percent !== null && <p className="font-semibold tabular-nums">{Math.floor(percent)}%</p>}
      </div>
      <WorkingBar label={title} percent={percent} />
      <p className="mt-2 flex flex-wrap gap-x-4 tabular-nums text-muted-foreground">
        {stage === "downloading" && progress ? (
          <>
            <span>{formatBytes(progress.downloadedBytes)}{progress.totalBytes ? ` of ${formatBytes(progress.totalBytes)}` : ""}</span>
            {!!progress.speed && <span>{formatBytes(progress.speed)} per second</span>}
            {progress.eta !== null && <span>{timeLeft(progress.eta)}</span>}
          </>
        ) : note}
      </p>
    </div>
  );
}
