import { useRef, useState } from "react";
import { WaveStage } from "@/components/three/WaveStage";
import { useDownload } from "@/lib/hooks/useDownload";
import { calmScroll } from "@/lib/utils/calm-scroll";
import type { Platform } from "@/lib/utils/url-validator";
import { FAQ } from "./FAQ";
import { FeatureComparison } from "./FeatureComparison";
import { FetchingCard } from "./FetchingCard";
import { HowItWorks } from "./HowItWorks";
import { PlatformTabs } from "./PlatformTabs";
import { StatsStrip } from "./StatsStrip";
import { Tray } from "./Tray";
import { UrlInput } from "./UrlInput";
import { VideoCard } from "./VideoCard";

interface Props {
  platform: Platform;
  title: string;
  subtitle: string;
}

export function Downloader({ platform, title, subtitle }: Props) {
  const dl = useDownload(platform);
  const [url, setUrl] = useState<string>(() => window.history.state?.url ?? ""); // a link pasted on another site's page
  const [format, setFormat] = useState<"mp4" | "mp3">("mp4"); // one switch, shown on the result and in the steps
  const lastUrl = useRef("");
  const linkRef = useRef<HTMLInputElement>(null);

  const handleSubmit = async () => {
    lastUrl.current = url;
    await dl.fetchInfo(url);
  };
  const toLink = () => {
    calmScroll(linkRef.current, "center");
    linkRef.current?.focus({ preventScroll: true });
  };

  const working = dl.isFetchingInfo || dl.status === "downloading";
  const signal = working ? "working" : dl.status === "done" ? "done" : "idle";
  const result = dl.isFetchingInfo ? "fetching" : dl.videoInfo ? "video" : null;

  return (
    <div>
      <section className="mx-auto w-full max-w-6xl px-4 pt-8 md:px-6 md:pt-10">
        <h1 className="max-w-3xl text-[32px] font-bold leading-[1.18] md:text-[48px] md:leading-[1.08]">{title}</h1>
        <p className="mt-3 max-w-4xl text-muted-foreground md:text-lg">{subtitle}</p>

        <div data-wave-area className="panel relative z-10 mt-7">
          <div className="absolute left-3 top-3 z-10 md:left-5 md:top-5"><PlatformTabs /></div>
          <WaveStage state={signal} className="mt-14 h-[185px] md:mt-0 md:h-[290px] md:rounded-t-[15px]" />
          <div className="relative z-10 px-3 pb-4 md:px-5 md:pb-6">
            <UrlInput ref={linkRef} platform={platform} url={url} onChange={setUrl} onSubmit={handleSubmit} loading={dl.isFetchingInfo} error={dl.error} />
          </div>
        </div>

        <div aria-live="polite">
          <Tray name={result}>
            {result === "fetching" ? (
              <FetchingCard />
            ) : (
              dl.videoInfo && (
                <VideoCard
                  info={dl.videoInfo}
                  status={dl.status}
                  progress={dl.progress}
                  format={format}
                  onFormat={setFormat}
                  onDownload={(quality) => lastUrl.current && dl.startDownload(lastUrl.current, format, quality)}
                />
              )
            )}
          </Tray>
          {!result && <StatsStrip />}
        </div>
      </section>

      <div className="mt-20 space-y-20 md:mt-24 md:space-y-24">
        <HowItWorks url={url} format={format} onFormat={setFormat} onLink={toLink} />
        <FeatureComparison />
        <FAQ />
      </div>
    </div>
  );
}
