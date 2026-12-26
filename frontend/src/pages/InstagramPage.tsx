import { JsonLd, Seo } from "@/components/seo/Seo";
import { Downloader } from "@/components/downloader/Downloader";

export default function InstagramPage() {
  return (
    <>
      <Seo
        title="Instagram Video & Reels Downloader — Free HD MP4 — VideoSave"
        description="Download Instagram Reels, videos, and posts in high quality MP4 or extract audio as MP3. Fast, free, no sign-up required."
      />
      <JsonLd
        data={{
          "@type": "SoftwareApplication",
          name: "VideoSave — Instagram Downloader",
          applicationCategory: "MultimediaApplication",
          operatingSystem: "Any",
          offers: { "@type": "Offer", price: 0, priceCurrency: "USD" },
        }}
      />
      <Downloader
        platform="instagram"
        title="Instagram to MP4 video, instantly."
        subtitle="Save Instagram Reels, posts, and videos in high quality MP4 format or extract audio as MP3. Fast, secure, and free."
      />
    </>
  );
}
