import { useGetDownloadStats } from "@workspace/api-client-react";
import { formatNumber } from "@/lib/utils/format";

/** One plain sentence from real counts. Shows nothing until there is something to say. */
export function StatsStrip() {
  const { data } = useGetDownloadStats();
  if (!data?.totalDownloads) return null;
  return (
    <p className="mt-6 text-sm tabular-nums text-muted-foreground">
      {formatNumber(data.totalDownloads)} {data.totalDownloads === 1 ? "file" : "files"} saved by signed-in users, {formatNumber(data.downloadsToday)} of them today.
    </p>
  );
}
