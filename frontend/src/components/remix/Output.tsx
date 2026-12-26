import { useEffect, useRef } from "react";
import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { isRendering, mediaUrl, type Remix } from "@/lib/remix/api";
import { deadline, formatTime } from "@/lib/remix/draft";
import { calmScroll } from "@/lib/utils/calm-scroll";
import { formatBytes } from "@/lib/utils/format";

/** The finished file, to play before downloading. Comes into view when it has just been made. */
export function Output({ remix, changed }: { remix: Remix; changed: boolean }) {
  const box = useRef<HTMLElement>(null);
  const busy = isRendering(remix);
  const wasBusy = useRef(busy);
  useEffect(() => {
    if (wasBusy.current && !busy) calmScroll(box.current, "end");
    wasBusy.current = busy;
  }, [busy]);

  if (busy || !remix.mediaUrl) return null;
  return (
    <section ref={box} aria-label="Finished remix" className="grid gap-4 groove border-t py-4 sm:grid-cols-[minmax(0,320px)_1fr] sm:gap-6">
      {remix.mediaFormat === "mp3" ? (
        <audio key={remix.mediaUrl} src={mediaUrl(remix.mediaUrl)} controls preload="metadata" className="w-full self-center" />
      ) : (
        <video key={remix.mediaUrl} src={mediaUrl(remix.mediaUrl)} controls preload="metadata" className="aspect-video w-full rounded-xl bg-foreground shadow-[0_0_0_1px_rgb(18_33_31/0.4),0_1px_0_1px_#fff]" />
      )}
      <div className="self-center text-sm">
        <h2 dir="auto" className="font-semibold">{changed ? "The last version you made" : "Finished remix"}</h2>
        <p className="mt-1 tabular-nums text-muted-foreground">
          {formatTime(remix.outputDuration ?? 0)} long, {formatBytes(remix.outputSize)}
        </p>
        {changed && <p className="mt-2 text-warning">You've changed the remix since. Make it again to hear the changes.</p>}
        {remix.expiresAt && (
          <p className="mt-2 text-muted-foreground">Download it before {deadline(remix.expiresAt)}. The file is deleted after that.</p>
        )}
        {changed && (
          <Button asChild variant="outline" size="sm" className="mt-3">
            <a href={mediaUrl(remix.mediaUrl, true)}><Download /> Download this version</a>
          </Button>
        )}
      </div>
    </section>
  );
}
