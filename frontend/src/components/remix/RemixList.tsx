import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { isRendering, type Remix } from "@/lib/remix/api";
import { formatRelative } from "@/lib/utils/format";
import { cn } from "@/lib/utils";

function describe(remix: Remix): string {
  if (isRendering(remix)) return remix.progress === null ? "Waiting to start" : `Making it, ${remix.progress}%`;
  if (remix.status === "failed") return "Could not be made";
  if (remix.mediaUrl) return remix.needsRender ? "Changed since it was made" : "Ready to download";
  return `${remix.tracks.length} ${remix.tracks.length === 1 ? "section" : "sections"}, not made yet`;
}

interface Props {
  remixes: Remix[];
  loading: boolean;
  currentId: string | null;
  onOpen: (remix: Remix | null) => void;
  onDelete: (remix: Remix) => void;
}

export function RemixList({ remixes, loading, currentId, onOpen, onDelete }: Props) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="p-3">
        <Button variant="outline" className="w-full" onClick={() => onOpen(null)}>
          <Plus /> New remix
        </Button>
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto border-t" aria-label="Remixes">
        {!loading && remixes.length === 0 && (
          <li className="p-4 text-sm text-muted-foreground">
            No remixes yet. Add two songs from your library and the remix is saved here.
          </li>
        )}
        {remixes.map((remix) => {
          const current = remix.id === currentId;
          return (
            <li key={remix.id} className={cn("flex items-center border-b pr-2 transition-colors", current ? "bg-accent" : "hover:bg-accent/60")}>
              <button
                type="button"
                aria-current={current || undefined}
                onClick={() => onOpen(remix)}
                className="min-w-0 flex-1 rounded-md px-3 py-2.5 text-left -outline-offset-2"
              >
                <span dir="auto" className="block truncate text-sm font-medium">{remix.title}</span>
                <span className="flex justify-between gap-3 text-xs tabular-nums text-muted-foreground">
                  <span>{describe(remix)}</span>
                  <span>{formatRelative(remix.updatedAt)}</span>
                </span>
              </button>
              <Button variant="ghost" size="icon" disabled={isRendering(remix)} onClick={() => onDelete(remix)} title="Delete remix" aria-label={`Delete ${remix.title}`}>
                <Trash2 />
              </Button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
