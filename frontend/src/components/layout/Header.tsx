import { useState } from "react";
import { Link, useLocation } from "wouter";
import { useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Menu, X } from "lucide-react";
import { toast } from "sonner";
import { signOut, useGetCurrentUser } from "@workspace/api-client-react";
import { Logo } from "@/components/common/Logo";
import { SLIDE } from "@/components/common/Segmented";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/tiktok", match: ["/", "/tiktok"], label: "TikTok" },
  { href: "/youtube", match: ["/youtube"], label: "YouTube" },
  { href: "/instagram", match: ["/instagram"], label: "Instagram" },
  { href: "/vimeo", match: ["/vimeo"], label: "Vimeo" },
  { href: "/remix", match: ["/remix"], label: "Remix" },
  { href: "/blog", match: ["/blog"], label: "Blog" },
  { href: "/history", match: ["/history"], label: "History" },
];

export function Header() {
  const [location, navigate] = useLocation();
  const [open, setOpen] = useState(false);
  const { data } = useGetCurrentUser();
  const user = data?.user ?? null;
  const queryClient = useQueryClient();
  // Remix works for the owner only, so it is hidden from signed-in accounts that can't use it
  const items = user && !user.remixEnabled ? NAV.filter((i) => i.href !== "/remix") : NAV;

  const handleLogout = () => {
    setOpen(false);
    signOut();
    navigate("/");
    queryClient.removeQueries({ type: "inactive" });
    void queryClient.resetQueries(); // forgets everything about the account
    toast.success("Signed out.");
  };

  const link = (item: (typeof NAV)[number], mobile = false) => {
    const active = item.match.includes(location);
    return (
      <Link
        key={item.href}
        href={item.href}
        onClick={() => setOpen(false)}
        aria-current={active ? "page" : undefined}
        className={cn(
          "relative rounded-md px-3 text-sm font-medium transition-colors",
          mobile ? "flex min-h-11 items-center" : "py-2",
          active ? "font-semibold text-primary-strong" : "text-muted-foreground hover:text-foreground",
        )}
      >
        {active && (
          <motion.span
            layoutId={mobile ? "nav-active-mobile" : "nav-active"}
            className="well absolute inset-0 rounded-md"
            transition={SLIDE}
          />
        )}
        <span className="relative">{item.label}</span>
      </Link>
    );
  };

  const account = user ? (
    <>
      <span className="max-w-40 truncate text-sm text-muted-foreground">{user.username || user.email}</span>
      <Button variant="ghost" size="sm" onClick={handleLogout}>
        Sign out
      </Button>
    </>
  ) : (
    <>
      <Button asChild variant="ghost" size="sm">
        <Link href="/auth/login" onClick={() => setOpen(false)}>Sign in</Link>
      </Button>
      <Button asChild size="sm">
        <Link href="/auth/register" onClick={() => setOpen(false)}>Create account</Link>
      </Button>
    </>
  );

  return (
    <header className="sticky top-0 z-40 bg-card shadow-[0_1px_0_hsl(180_12%_82%),0_3px_0_hsl(180_10%_74%),0_8px_16px_-6px_rgb(18_33_31/0.2)]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground"
      >
        Skip to content
      </a>
      <div className="flex h-[57px] items-center gap-6 px-4 md:px-6">
        <Logo />
        <nav aria-label="Main" className="hidden items-center gap-1 lg:flex">
          {items.map((item) => link(item))}
        </nav>
        <div className="ml-auto hidden items-center gap-2 lg:flex">{account}</div>
        <Button
          variant="ghost"
          size="icon"
          className="ml-auto lg:hidden"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          aria-controls="mobile-menu"
          aria-label={open ? "Close menu" : "Open menu"}
        >
          {open ? <X /> : <Menu />}
        </Button>
      </div>
      {open && (
        <div id="mobile-menu" className="border-t px-4 py-3 lg:hidden">
          <nav aria-label="Main">{items.map((item) => link(item, true))}</nav>
          <div className="mt-3 flex items-center justify-end gap-2 border-t pt-3">{account}</div>
        </div>
      )}
    </header>
  );
}
