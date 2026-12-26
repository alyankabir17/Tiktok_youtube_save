import { Link, useRoute } from "wouter";
import { BLOG_POSTS } from "@workspace/api-client-react";
import { Button } from "@/components/ui/button";
import { JsonLd, Seo } from "@/components/seo/Seo";
import { ChevronRight, ArrowLeft } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { formatDate } from "@/lib/utils/format";

export default function BlogPostPage() {
  const [, params] = useRoute("/blog/:slug");
  const slug = params?.slug ?? "";
  const data = BLOG_POSTS.find((p) => p.slug === slug);

  if (!data) {
    return (
      <div className="mx-auto w-full max-w-6xl px-4 py-12 md:px-6">
        <div className="panel max-w-2xl p-6 md:p-8">
          <h1 className="text-[28px] font-bold leading-tight">Post not found</h1>
          <p className="mt-3 text-muted-foreground">It may have been moved or doesn't exist.</p>
          <Button asChild variant="outline" className="mt-6"><Link href="/blog"><ArrowLeft /> Back to blog</Link></Button>
        </div>
      </div>
    );
  }

  const related = BLOG_POSTS.filter((p) => p.slug !== data.slug).slice(0, 3);

  return (
    <div className="mx-auto w-full max-w-6xl px-4 md:px-6 py-10 md:py-14">
      <Seo
        title={`${data.title} — VideoSave Blog`}
        description={data.excerpt}
      />
      <JsonLd
        data={{
          "@type": "BlogPosting",
          headline: data.title,
          description: data.excerpt,
          datePublished: data.publishedAt,
          author: { "@type": "Organization", name: "VideoSave" },
        }}
      />

      <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-sm text-muted-foreground mb-8">
        <Link href="/" className="hover:text-foreground">Home</Link>
        <ChevronRight className="h-3.5 w-3.5" />
        <Link href="/blog" className="hover:text-foreground">Blog</Link>
        <ChevronRight className="h-3.5 w-3.5" />
        <span className="text-foreground truncate">{data.title}</span>
      </nav>

      <article className="min-w-0">
        <div className="panel p-5 md:p-10">
        <header className="mb-8">
          <h1 className="text-[30px] font-bold leading-tight md:text-[44px]">{data.title}</h1>
          <p className="mt-3 text-muted-foreground">{data.excerpt}</p>
          <p className="mt-4 text-sm tabular-nums text-muted-foreground">Published {formatDate(data.publishedAt)}</p>
        </header>

        <div className="prose max-w-[70ch] text-foreground prose-headings:tracking-tight prose-headings:text-foreground prose-a:text-primary prose-strong:text-foreground prose-code:text-foreground">
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={{ h1: "h2" }}>{data.contentMarkdown}</ReactMarkdown>
        </div>

        </div>

        {related.length > 0 && (
          <div className="mt-14">
            <h2 className="text-2xl font-bold mb-5">Keep reading</h2>
            <ul className="panel px-5 md:px-7">
              {related.map((p) => (
                <li key={p.slug} className="not-last:border-b">
                  <Link href={`/blog/${p.slug}`} className="group block py-4">
                    <h3 className="font-semibold transition-colors group-hover:text-primary">{p.title}</h3>
                    <p className="mt-1 text-sm text-muted-foreground">{p.excerpt}</p>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </article>
    </div>
  );
}
