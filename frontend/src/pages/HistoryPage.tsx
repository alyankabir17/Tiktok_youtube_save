import { useState } from "react";
import { Link } from "wouter";
import { useQueryClient } from "@tanstack/react-query";
import {
  useGetCurrentUser,
  useListHistory,
  useDeleteHistoryItem,
  getListHistoryQueryKey,
  toApiUrl,
} from "@workspace/api-client-react";
import type { HistoryItem } from "@workspace/api-client-react";
import { Button } from "@/components/ui/button";
import { Seo } from "@/components/seo/Seo";
import { AlertCircle, Download, ExternalLink, Film, Music, Trash2 } from "lucide-react";
import { ConfirmDelete } from "@/components/common/ConfirmDelete";
import { formatBytes, formatRelative } from "@/lib/utils/format";
import { PLATFORM_NAMES } from "@/lib/utils/url-validator";
import { errorText } from "@/lib/remix/api";
import { deadline } from "@/lib/remix/draft";
import { toast } from "sonner";
import { AnimatePresence, motion } from "framer-motion";

export default function HistoryPage() {
  const { data: meData, isLoading: meLoading, error: meError, refetch: refetchMe } = useGetCurrentUser();
  const user = meData?.user ?? null;
  const [page, setPage] = useState(1);
  const pageSize = 20;
  const { data, isLoading, error, refetch } = useListHistory(page, pageSize, !!user);
  const queryClient = useQueryClient();
  const del = useDeleteHistoryItem();

  const [removing, setRemoving] = useState<HistoryItem | null>(null);
  const seo = <Seo title="Download History — VideoSave" description="Your private record of saved videos." />;
  const frame = "mx-auto w-full max-w-6xl px-4 py-8 md:py-10 md:px-6";

  if (!meLoading && !user) {
    return (
      <div className={frame}>
        {seo}
        <div className="panel max-w-2xl p-6 md:p-8">
        <h1 className="text-[28px] font-bold leading-tight">Your downloads, kept tidy.</h1>
        <p className="mt-3 text-muted-foreground">
          {meError
            ? `Your history can't be shown right now. ${errorText(meError)}`
            : "Sign in to keep a private record of every video you've saved with VideoSave."}
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          {meError ? (
            <Button onClick={() => refetchMe()}>Try again</Button>
          ) : (
            <>
              <Button asChild><Link href="/auth/login">Sign in</Link></Button>
              <Button asChild variant="outline"><Link href="/auth/register">Create free account</Link></Button>
            </>
          )}
        </div>
        </div>
      </div>
    );
  }

  const handleDelete = async (id: string) => {
    try {
      await del.mutateAsync(id);
      queryClient.invalidateQueries({ queryKey: getListHistoryQueryKey() });
      toast.success("Removed from history.");
    } catch (e) {
      toast.error(`Not removed. ${errorText(e)}`);
    }
  };

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const loading = meLoading || isLoading;

  return (
    <div className={frame}>
      {seo}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">Your history</h1>
          <p className="mt-1 text-sm tabular-nums text-muted-foreground">
            {loading ? "Loading…" : `${total} saved ${total === 1 ? "item" : "items"}`}
          </p>
        </div>
        <div className="flex gap-3">
          <Button asChild variant="outline" size="sm"><Link href="/">New TikTok</Link></Button>
          <Button asChild variant="outline" size="sm"><Link href="/youtube">New YouTube</Link></Button>
        </div>
      </div>

      {error ? (
        <p role="alert" className="panel mt-6 flex flex-wrap items-center gap-3 p-5 text-sm text-destructive">
          <AlertCircle aria-hidden className="h-4 w-4" /> Your history could not be loaded. {errorText(error)}
          <Button variant="outline" size="sm" onClick={() => refetch()}>Try again</Button>
        </p>
      ) : !loading && items.length === 0 ? (
        <div className="panel mt-6 p-6 md:p-8">
          <p className="text-muted-foreground">Nothing saved yet. Paste a link on the homepage to get started.</p>
          <Button asChild className="mt-5"><Link href="/">Go to the homepage</Link></Button>
        </div>
      ) : (
        <ul className="panel mt-6 px-4 md:px-6">
          {loading &&
            [0, 1, 2, 3].map((i) => (
              <li key={i} aria-hidden className="flex items-center gap-4 py-3.5 not-last:border-b">
                <div className="placeholder-pulse h-14 w-24 rounded-md" />
                <div className="placeholder-pulse h-4 w-1/2 rounded-sm" />
              </li>
            ))}
          <AnimatePresence initial={false}>
            {items.map((it) => (
              <motion.li
                key={it.id}
                layout="position"
                exit={{ opacity: 0 }}
                transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
                className="flex items-center gap-4 py-3.5 not-last:border-b max-sm:flex-wrap max-sm:gap-y-1"
              >
                <div className="well grid h-14 w-24 shrink-0 place-items-center overflow-hidden rounded-lg text-muted-foreground">
                  {it.thumbnailUrl ? (
                    <img src={it.thumbnailUrl} alt="" loading="lazy" className="h-full w-full object-cover" />
                  ) : it.format === "mp3" ? (
                    <Music aria-hidden className="h-5 w-5" />
                  ) : (
                    <Film aria-hidden className="h-5 w-5" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <p dir="auto" className="truncate text-left font-medium">{it.videoTitle || it.originalUrl}</p>
                  <p className="mt-0.5 flex flex-wrap gap-x-3 text-sm tabular-nums text-muted-foreground">
                    <span>{PLATFORM_NAMES[it.platform]}</span>
                    <span>{it.format.toUpperCase()}{it.quality ? ` ${it.quality}` : ""}</span>
                    <span>{formatBytes(it.fileSize)}</span>
                    <span>{formatRelative(it.downloadedAt)}</span>
                    {it.expiresAt && <span>Download again before {deadline(it.expiresAt)}</span>}
                  </p>
                </div>
                <div className="flex shrink-0 max-sm:w-full max-sm:justify-end">
                  {it.downloadUrl && (
                    <Button asChild variant="ghost" size="icon">
                      <a href={toApiUrl(it.downloadUrl)} title="Download again" aria-label="Download again">
                        <Download />
                      </a>
                    </Button>
                  )}
                  <Button asChild variant="ghost" size="icon">
                    <a href={it.originalUrl} target="_blank" rel="noreferrer" title="Open original" aria-label="Open original">
                      <ExternalLink />
                    </a>
                  </Button>
                  <Button variant="ghost" size="icon" onClick={() => setRemoving(it)} disabled={del.isPending} title="Remove" aria-label="Remove from history">
                    <Trash2 />
                  </Button>
                </div>
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}

      {pages > 1 && (
        <div className="mt-6 flex items-center justify-center gap-3">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
          <span className="text-sm tabular-nums text-muted-foreground">Page {page} of {pages}</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
        </div>
      )}

      <ConfirmDelete
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={`Remove “${removing?.videoTitle || "this item"}”?`}
        action="Remove"
        onConfirm={() => removing && handleDelete(removing.id)}
      >
        It disappears from your history{removing?.downloadUrl ? ", and our copy of the file is deleted" : ""}. The file you downloaded stays on your device.
      </ConfirmDelete>
    </div>
  );
}
