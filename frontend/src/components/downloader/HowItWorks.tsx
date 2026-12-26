import type { ReactNode } from "react";
import { ArrowUp, Film, Link2, Music } from "lucide-react";
import { Segmented } from "@/components/common/Segmented";
import { Button } from "@/components/ui/button";

interface Props {
  url: string;
  format: "mp4" | "mp3";
  onFormat: (format: "mp4" | "mp3") => void;
  onLink: () => void;
}

/** The three steps, each with the control it talks about. They work the device above. */
export function HowItWorks({ url, format, onFormat, onLink }: Props) {
  const steps: { title: string; body: string; control: ReactNode }[] = [
    {
      title: "Paste the link",
      body: "Copy any TikTok, YouTube, Instagram or Vimeo URL from the share menu and paste it into the slot.",
      control: (
        <button type="button" onClick={onLink} className="field flex h-11 w-full max-w-72 items-center gap-2 rounded-md px-3 text-left text-sm text-muted-foreground transition-colors hover:border-primary">
          <Link2 aria-hidden className="h-4 w-4 shrink-0" />
          <span className="truncate">{url || "Go to the link slot"}</span>
        </button>
      ),
    },
    {
      title: "Pick quality & format",
      body: "Choose MP4 for video or MP3 for audio. Then pick the resolution or bitrate you want.",
      control: (
        <Segmented
          id="step-format"
          label="Format"
          value={format}
          onChange={onFormat}
          options={{ mp4: <><Film aria-hidden /> Video</>, mp3: <><Music aria-hidden /> MP3</> }}
        />
      ),
    },
    {
      title: "Hit download",
      body: "Your file starts downloading as soon as it's ready. No fake buttons, no ads.",
      control: <Button size="lg" onClick={onLink}><ArrowUp /> Start with a link</Button>,
    },
  ];
  return (
    <section className="mx-auto w-full max-w-6xl px-4 md:px-6">
      <h2 className="text-[28px] font-bold leading-tight">Three steps. That's it.</h2>
      <ol className="panel mt-6 grid md:grid-cols-3">
        {steps.map((step, i) => (
          <li key={step.title} className="flex flex-col p-5 max-md:not-last:border-b md:p-7 md:not-last:border-r">
            <div className="flex h-14 items-center">{step.control}</div>
            <h3 className="mt-5 font-semibold">
              <span className="mr-2 tabular-nums text-primary">{i + 1}</span>
              {step.title}
            </h3>
            <p className="mt-1.5 max-w-[46ch] text-muted-foreground">{step.body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
