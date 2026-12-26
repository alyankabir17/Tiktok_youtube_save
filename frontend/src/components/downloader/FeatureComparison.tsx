import { Check, X } from "lucide-react";

const ROWS = [
  ["No watermark", true, false],
  ["HD quality (1080p+)", true, false],
  ["MP3 audio extraction", true, true],
  ["Zero ads or pop-ups", true, false],
  ["No app required", true, true],
  ["No sign-up to download", true, false],
  ["Free download history", true, false],
  ["Files auto-deleted from server", true, false],
] as const;

function Mark({ yes, ours }: { yes: boolean; ours?: boolean }) {
  const Icon = yes ? Check : X;
  return (
    <span className={yes && ours ? "font-semibold text-primary" : "text-muted-foreground"}>
      <Icon aria-hidden className="mr-1.5 inline h-4 w-4" />
      {yes ? "Yes" : "No"}
    </span>
  );
}

export function FeatureComparison() {
  return (
    <section className="mx-auto w-full max-w-6xl px-4 md:px-6">
      <h2 className="text-[28px] font-bold leading-tight">Why pick VideoSave?</h2>
      <p className="mt-2 text-muted-foreground">An honest comparison with most other downloader sites.</p>
      <div className="panel mt-6 px-4 pb-1 md:px-7">
      <table className="w-full text-left">
        <thead>
          <tr className="groove text-sm">
            <th scope="col" className="py-3 font-semibold">Feature</th>
            <th scope="col" className="w-28 py-3 font-semibold md:w-48">VideoSave</th>
            <th scope="col" className="w-24 py-3 font-semibold md:w-48">Most sites</th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([label, ours, theirs]) => (
            <tr key={label} className="not-last:border-b">
              <th scope="row" className="py-3 pr-4 font-normal">{label}</th>
              <td className="py-3"><Mark yes={ours} ours /></td>
              <td className="py-3"><Mark yes={theirs} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </section>
  );
}
