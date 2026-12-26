import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { errorText, sendFile, SONGS } from "./api";

export const FILE_TYPES = [".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus", ".mp4", ".mov", ".mkv", ".webm"];
const MAX_MB = 500; // MAX_DOWNLOAD_SIZE_MB in the backend

export interface FileCopy {
  id: string;
  name: string;
  songId: string | null; // set when the file replaces one that was deleted
  percent: number | null; // null while it waits for its turn
  done: boolean;
  error: string | null;
}

function problem(file: File): string | null {
  if (!FILE_TYPES.some((type) => file.name.toLowerCase().endsWith(type))) return "This type of file isn't supported.";
  if (file.size > MAX_MB * 1024 ** 2) return `This file is larger than ${MAX_MB} MB.`;
  if (!file.size) return "This file is empty.";
  return null;
}

/** Copies chosen files into the app one after another. Goes on when the import window is closed. */
export function useFiles(onReplaceFailed: (message: string) => void) {
  const client = useQueryClient();
  const [copies, setCopies] = useState<FileCopy[]>([]);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const patch = (id: string, change: Partial<FileCopy>) =>
    setCopies((all) => all.map((c) => (c.id === id ? { ...c, ...change } : c)));

  const add = (files: File[], songId: string | null = null) => {
    for (const file of files) {
      const id = crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
      const error = problem(file);
      if (songId && error) {
        onReplaceFailed(error);
        continue;
      }
      setCopies((all) => [...all, { id, name: file.name, songId, percent: null, done: false, error }]);
      if (error) continue;
      queue.current = queue.current.then(async () => {
        patch(id, { percent: 0 });
        try {
          await sendFile(file, songId, (percent) => patch(id, { percent }));
          await client.invalidateQueries({ queryKey: SONGS });
          patch(id, { done: true });
        } catch (e) {
          patch(id, { error: errorText(e) });
          if (songId) onReplaceFailed(errorText(e));
        }
      });
    }
  };

  const busy = copies.some((c) => !c.done && !c.error);
  useEffect(() => {
    if (!busy) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [busy]);

  return { copies, add, clearFinished: () => setCopies((all) => all.filter((c) => !c.done && !c.error)) };
}
