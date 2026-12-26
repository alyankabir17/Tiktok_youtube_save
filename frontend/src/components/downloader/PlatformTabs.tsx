import { Link, useLocation } from "wouter";
import { motion } from "framer-motion";
import { SLIDE } from "@/components/common/Segmented";
import { cn } from "@/lib/utils";

const TABS = [
  { href: "/tiktok", match: ["/", "/tiktok"], label: "TikTok" },
  { href: "/youtube", match: ["/youtube"], label: "YouTube" },
  { href: "/instagram", match: ["/instagram"], label: "Instagram" },
  { href: "/vimeo", match: ["/vimeo"], label: "Vimeo" },
];

export function PlatformTabs() {
  const [location] = useLocation();
  return (
    <nav aria-label="Choose a site" className="well inline-flex rounded-xl p-1">
      {TABS.map((tab) => {
        const active = tab.match.includes(location);
        return (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "relative rounded-md px-2 py-2 text-sm min-[400px]:px-2.5 sm:px-4 font-semibold transition-colors pointer-coarse:py-3",
              active ? "text-primary-strong" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {active && (
              <motion.span
                layoutId="platform-tab"
                className="cap absolute inset-0 rounded-md"
                transition={SLIDE}
              />
            )}
            <span className="relative">{tab.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
