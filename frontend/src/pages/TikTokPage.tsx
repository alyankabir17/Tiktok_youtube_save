import { JsonLd, Seo } from "@/components/seo/Seo";
import { Downloader } from "@/components/downloader/Downloader";

export default function TikTokPage() {
  return (
    <>
      <Seo
        title="TikTok Video Downloader Without Watermark — Free HD — VideoSave"
        description="Download TikTok videos without watermark in HD. Free, fast, no app or sign-up required. Save TikToks as MP4 video or MP3 audio."
      />
      <JsonLd
        data={{
          "@type": "SoftwareApplication",
          name: "VideoSave — TikTok Downloader",
          applicationCategory: "MultimediaApplication",
          operatingSystem: "Any",
          offers: { "@type": "Offer", price: 0, priceCurrency: "USD" },
        }}
      />
      <Downloader
        platform="tiktok"
        title="Save TikToks without the watermark."
        subtitle="Paste any TikTok link and grab the video in HD or extract the audio as MP3. No app, no sign-up, no ads."
      />
    </>
  );
}
