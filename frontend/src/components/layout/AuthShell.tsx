import type { ReactNode } from "react";
import { WaveStage } from "@/components/three/WaveStage";

interface Props {
  title: string;
  subtitle: string;
  children: ReactNode;
}

export function AuthShell({ title, subtitle, children }: Props) {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 md:px-6 md:py-14">
      <div data-wave-area className="panel grid items-stretch overflow-hidden md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <div className="p-5 pb-7 sm:p-8 md:p-10">
          <h1 className="text-[28px] font-bold leading-tight">{title}</h1>
          <p className="mt-2 text-muted-foreground">{subtitle}</p>
          <div className="mt-7">{children}</div>
        </div>
        <div className="hidden flex-col justify-between border-l md:flex">
          <WaveStage className="min-h-72 flex-1" />
          <div className="p-8 pt-0">
            <p className="text-xl font-bold">The downloader that respects your time.</p>
            <p className="mt-2 max-w-[46ch] text-muted-foreground">
              Free, fast, no shady ads. Save TikToks watermark-free or pull MP3s from any YouTube link in seconds.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
