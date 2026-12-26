import { Link } from "wouter";
import { useGetCurrentUser } from "@workspace/api-client-react";
import { Logo } from "@/components/common/Logo";

const TOOLS = [
  ["/tiktok", "TikTok Downloader"],
  ["/youtube", "YouTube Downloader"],
  ["/instagram", "Instagram Downloader"],
  ["/vimeo", "Vimeo Downloader"],
  ["/history", "Download History"],
];
const BLOG = ["/blog", "Blog"];
const ACCOUNT = [
  ["/auth/register", "Create account"],
  ["/auth/login", "Sign in"],
];

function Links({ title, links }: { title: string; links: string[][] }) {
  return (
    <div>
      <h2 className="text-sm font-semibold">{title}</h2>
      <ul className="mt-2 text-sm text-muted-foreground">
        {links.map(([href, label]) => (
          <li key={href}>
            <Link href={href} className="inline-block py-1.5 hover:text-primary hover:underline">{label}</Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Footer() {
  const { data: me } = useGetCurrentUser();
  return (
    <footer className="mt-24 border-t border-border shadow-[inset_0_1px_0_#fff]">
      <div className="mx-auto w-full max-w-6xl px-4 py-12 md:px-6">
        <div className="grid gap-8 md:grid-cols-[2fr_1fr_1fr]">
          <div>
            <Logo />
            <p className="mt-3 max-w-sm text-sm text-muted-foreground">
              The fastest way to save TikTok videos without watermark and convert YouTube to MP4 or MP3.
              No ads. No sign-up required.
            </p>
          </div>
          <Links title="Tools" links={TOOLS} />
          <Links title="Resources" links={me?.user ? [BLOG] : [BLOG, ...ACCOUNT]} />
        </div>
        <div className="mt-10 flex flex-col gap-3 border-t pt-6 text-xs shadow-[inset_0_1px_0_#fff] text-muted-foreground md:flex-row md:justify-between">
          <p>© {new Date().getFullYear()} VideoSave. Built for creators and casual savers.</p>
          <p className="max-w-md">
            Please respect copyright — only download videos you own or have permission to use.
            VideoSave is not affiliated with TikTok or YouTube.
          </p>
        </div>
      </div>
    </footer>
  );
}
