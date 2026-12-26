/** Placeholder in the shape of the result, so nothing jumps when it arrives. */
export function FetchingCard() {
  return (
    <div role="status" className="grid gap-6 md:grid-cols-[300px_1fr]">
      <div className="placeholder-pulse aspect-video rounded-xl" />
      <div>
        <p className="font-semibold">Reading the link…</p>
        <p className="mt-1 text-sm text-muted-foreground">This usually takes a few seconds.</p>
        <div className="placeholder-pulse mt-6 h-4 w-3/4 rounded-sm" />
        <div className="placeholder-pulse mt-2 h-4 w-1/2 rounded-sm" />
      </div>
    </div>
  );
}
