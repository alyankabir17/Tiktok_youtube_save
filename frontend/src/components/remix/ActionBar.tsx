import type { ReactNode } from "react";
import { AlertCircle, Download } from "lucide-react";
import { DrawnCheck } from "@/components/common/DrawnCheck";
import { WorkingBar } from "@/components/common/WorkingBar";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { isRendering, mediaUrl, type Remix } from "@/lib/remix/api";
import { formatTime } from "@/lib/remix/draft";

interface Props {
  remix: Remix | null;
  changed: boolean; // edited since the last file was made
  total: number;
  matchTempo: boolean;
  blocker: string | null;
  making: boolean;
  onMatchTempo: (on: boolean) => void;
  onMake: () => void;
  onCancel: () => void;
}

/** Always in view: the last settings, then progress, then the finished file. */
export function ActionBar({ remix, changed, total, matchTempo, blocker, making, onMatchTempo, onMake, onCancel }: Props) {
  const frame = (children: ReactNode) => <div className="relative z-30 bg-card px-4 pb-4 pt-3 shadow-[0_-1px_0_hsl(180_12%_80%),0_-6px_14px_-6px_rgb(18_33_31/0.18)] md:px-6">{children}</div>;

  if (remix && isRendering(remix)) {
    return frame(
      <section aria-label="Making the remix" className="flex items-center gap-6">
        <div className="min-w-0 flex-1">
          <div className="mb-2 flex items-baseline justify-between gap-4 text-sm">
            <p>
              <span role="status" className="font-semibold">{remix.status === "queued" ? "Waiting to start" : "Making your remix"}</span>
              <span className="ml-3 hidden text-muted-foreground sm:inline">You can leave this page while it works.</span>
            </p>
            <p className="tabular-nums text-muted-foreground">{remix.progress ?? 0}%</p>
          </div>
          <WorkingBar label="Making your remix" percent={remix.progress} />
        </div>
        <Button variant="outline" onClick={onCancel}>Cancel</Button>
      </section>,
    );
  }

  const ready = !!remix?.mediaUrl && !changed;
  return frame(
    <>
      {remix?.status === "failed" && (
        <p role="alert" className="mb-3 flex items-start gap-2 text-sm text-destructive">
          <AlertCircle aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
          <span>The remix could not be made. {remix.error}</span>
        </p>
      )}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <label className="flex cursor-pointer items-center gap-2 text-sm pointer-coarse:min-h-11" title="Speeds songs up or down by at most 12%, to match the first one">
          <Switch checked={matchTempo} onCheckedChange={onMatchTempo} />
          Match tempo to the first song
        </label>
        <p className="text-sm tabular-nums text-muted-foreground">Total {formatTime(total)}</p>
        <div className="ml-auto flex flex-wrap items-center gap-x-4 gap-y-2">
          {blocker && !ready && <p id="make-blocker" className="text-sm text-muted-foreground">{blocker}</p>}
          {ready ? (
            <>
              <p role="status" className="flex items-center gap-2 text-sm font-semibold text-primary [&_svg]:h-5 [&_svg]:w-5">
                <DrawnCheck /> Your remix is ready
              </p>
              <Button asChild size="lg" className="min-h-11 min-w-36">
                <a href={mediaUrl(remix.mediaUrl!, true)}><Download /> Download</a>
              </Button>
            </>
          ) : (
            <Button
              onClick={onMake}
              disabled={!!blocker || making}
              aria-describedby={blocker ? "make-blocker" : undefined}
              title="Ctrl+Enter"
              size="lg"
              className="min-h-11 min-w-36"
            >
              {making ? "Starting…" : remix?.mediaUrl ? "Make again" : "Make remix"}
            </Button>
          )}
        </div>
      </div>
    </>,
  );
}
