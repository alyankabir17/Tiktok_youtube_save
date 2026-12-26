import { useEffect, useRef, useState } from "react";
import { AlertCircle, Check, FileMusic } from "lucide-react";
import { Button } from "@/components/ui/button";
import { WorkingBar } from "@/components/common/WorkingBar";
import { FILE_TYPES, type useFiles } from "@/lib/remix/useFiles";
import { cn } from "@/lib/utils";

/** Songs from files. Drop them here or choose them; copying starts at once and goes on if the window closes. */
export function FileImport({ files, onClose }: { files: ReturnType<typeof useFiles>; onClose: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  // A file dropped beside the area would otherwise replace the page
  useEffect(() => {
    const ignore = (e: DragEvent) => e.preventDefault();
    window.addEventListener("dragover", ignore);
    window.addEventListener("drop", ignore);
    return () => {
      window.removeEventListener("dragover", ignore);
      window.removeEventListener("drop", ignore);
    };
  }, []);

  const added = files.copies.filter((c) => !c.songId);
  const busy = added.some((c) => !c.done && !c.error);

  return (
    <>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={(e) => !e.currentTarget.contains(e.relatedTarget as Node | null) && setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          files.add([...e.dataTransfer.files]);
        }}
        className={cn("well grid justify-items-center gap-3 rounded-xl px-4 py-8 text-center transition-colors", over && "bg-accent")}
      >
        <FileMusic aria-hidden className="h-7 w-7 text-primary-strong" />
        <p className="font-semibold">{over ? "Let go to add them" : "Drop songs or videos here"}</p>
        <Button onClick={() => input.current?.click()} variant={added.length ? "outline" : "default"}>Choose files</Button>
        <p className="max-w-[52ch] text-xs text-muted-foreground">
          MP3, M4A, WAV, FLAC, OGG, MP4, MOV, MKV or WEBM, up to 500 MB and 30 minutes each. The app works on a copy. Your original files stay as they are.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={FILE_TYPES.join()}
          onChange={(e) => {
            files.add([...(e.target.files ?? [])]);
            e.target.value = "";
          }}
        />
      </div>
      {added.length > 0 && (
        <>
          <ul aria-label="Files" className="min-h-0 flex-1 overflow-y-auto">
            {added.map((copy) => (
              <li key={copy.id} className="border-b py-2.5 text-sm last:border-0">
                <div className="flex items-center gap-3">
                  <span dir="auto" className="min-w-0 flex-1 truncate text-left font-medium">{copy.name}</span>
                  {copy.done ? (
                    <span className="flex items-center gap-1.5 text-primary"><Check aria-hidden className="h-4 w-4" /> Added</span>
                  ) : (
                    !copy.error && <span className="tabular-nums text-muted-foreground">{copy.percent === null ? "Waiting" : `${copy.percent}%`}</span>
                  )}
                </div>
                {copy.error ? (
                  <p role="alert" className="mt-1 flex gap-1.5 text-destructive"><AlertCircle aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />{copy.error}</p>
                ) : (
                  !copy.done && copy.percent !== null && <div className="mt-2"><WorkingBar label={`Copying ${copy.name}`} percent={copy.percent} /></div>
                )}
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-end gap-3">
            {busy && <p className="text-sm text-muted-foreground">You can close this window. Copying goes on.</p>}
            <Button variant={busy ? "outline" : "default"} onClick={onClose}>{busy ? "Close" : "Done"}</Button>
          </div>
        </>
      )}
    </>
  );
}
