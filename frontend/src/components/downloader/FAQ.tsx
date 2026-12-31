import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { JsonLd } from "@/components/seo/Seo";

const FAQS = [
  {
    q: "How do I download a TikTok video without watermark?",
    a: "Copy the TikTok video link from the share menu, paste it into VideoSave on the homepage, choose MP4, and click Download. The downloaded file has no watermark.",
  },
  {
    q: "Is it legal to download TikTok and YouTube videos?",
    a: "Downloading videos for personal use is generally fine in most countries. Re-uploading content you don't own may violate the platform's terms or copyright law. Always credit the original creator and respect their wishes.",
  },
  {
    q: "Can I download TikTok videos on iPhone or Android?",
    a: "Yes. VideoSave runs entirely in your mobile browser — no app required. Just copy the TikTok link, paste it here, and the file saves to your device.",
  },
  {
    q: "What video quality is available for download?",
    a: "TikTok videos download in their original quality, typically 1080p. YouTube videos are available in 360p, 720p, 1080p, 1440p, and 4K when the original upload supports it.",
  },
  {
    q: "How do I convert YouTube videos to MP3?",
    a: "Open the YouTube tab, paste the video URL, switch the format toggle to MP3, pick a bitrate (192 or 320 kbps), and click Download. The audio file saves directly to your device.",
  },
  {
    q: "Do I need to create an account?",
    a: "No. Downloading is free and anonymous. An optional free account lets you keep a private download history and gets you higher hourly limits.",
  },
  {
    q: "Is there a limit on how many videos I can download?",
    a: "Without an account you get 30 downloads per hour. With a free account you get 120 per hour. Each file can be up to 2 GB. We use these limits to keep the service fast for everyone.",
  },
  {
    q: "How long are files stored on your servers?",
    a: "Without an account, for 1 hour, so the file can be sent to you. If you're signed in, we may keep a private copy for 10 days so you can download it again from your history. After that it's permanently deleted, and you can delete it sooner by removing it from your history.",
  },
];

export function FAQ() {
  const questions = {
    "@type": "FAQPage",
    mainEntity: FAQS.map((f) => ({
      "@type": "Question",
      name: f.q,
      acceptedAnswer: { "@type": "Answer", text: f.a },
    })),
  };
  return (
    <section className="mx-auto w-full max-w-6xl px-4 md:px-6">
      <JsonLd data={questions} />
      <div className="grid gap-6 md:grid-cols-[1fr_2fr] md:gap-12">
        <div>
          <h2 className="text-[28px] font-bold leading-tight">Frequently asked questions</h2>
          <p className="mt-2 text-muted-foreground">Everything you might wonder before you save a clip.</p>
        </div>
        <Accordion type="single" collapsible className="panel px-4 md:px-7">
          {FAQS.map((f, i) => (
            <AccordionItem key={i} value={`q-${i}`}>
              <AccordionTrigger className="text-left text-base font-semibold">{f.q}</AccordionTrigger>
              <AccordionContent className="max-w-[65ch] text-base text-muted-foreground">{f.a}</AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </div>
    </section>
  );
}
