import { Link } from "wouter";
import { BLOG_POSTS } from "@workspace/api-client-react";
import { Seo } from "@/components/seo/Seo";
import { formatDate } from "@/lib/utils/format";

export default function BlogIndexPage() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 md:px-6 md:py-12">
      <Seo
        title="Blog — Video Downloader Guides & Tips — VideoSave"
        description="Tutorials, guides, and tips on downloading TikTok and YouTube videos."
      />
      <h1 className="text-[30px] font-bold leading-tight md:text-[48px]">Tips, guides, and how-tos.</h1>
      <p className="mt-3 text-muted-foreground md:text-lg">Everything we've learned about saving videos the right way.</p>

      <ul className="panel mt-8 px-4 md:px-7">
        {BLOG_POSTS.map((p) => (
          <li key={p.slug} className="not-last:border-b">
            <Link
              href={`/blog/${p.slug}`}
              className="group grid gap-1 py-6 md:grid-cols-[1fr_auto] md:gap-x-8"
            >
              <h2 className="text-xl font-semibold transition-colors group-hover:text-primary">{p.title}</h2>
              <time dateTime={p.publishedAt} className="text-sm tabular-nums text-muted-foreground md:pt-1">
                {formatDate(p.publishedAt)}
              </time>
              <p className="max-w-[65ch] text-muted-foreground">{p.excerpt}</p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
