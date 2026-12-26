import { JsonLd, Seo } from "@/components/seo/Seo";
import { Downloader } from "@/components/downloader/Downloader";

export default function VimeoPage() {
  return (
    <>
      <Seo
        title="Vimeo Video Downloader — Free HD MP4 & MP3 — VideoSave"
        description="Download Vimeo videos in HD MP4 or extract audio as MP3. Fast, free, no sign-up required. Works with public videos that aren't copy-protected."
      />
      <JsonLd
        data={{
          "@type": "SoftwareApplication",
          name: "VideoSave — Vimeo Downloader",
          applicationCategory: "MultimediaApplication",
          operatingSystem: "Any",
          offers: { "@type": "Offer", price: 0, priceCurrency: "USD" },
        }}
      />
      <Downloader
        platform="vimeo"
        title="Vimeo to MP4 or MP3, instantly."
        subtitle="Save public Vimeo videos in the highest available quality, or extract the audio as MP3. Copy-protected videos can't be saved."
      />
    </>
  );
}
