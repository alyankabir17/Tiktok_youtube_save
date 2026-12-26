export type Platform = "tiktok" | "youtube" | "vimeo" | "instagram";

export const PLATFORM_NAMES: Record<Platform, string> = {
  tiktok: "TikTok",
  youtube: "YouTube",
  instagram: "Instagram",
  vimeo: "Vimeo",
};

const SITES: [string, Platform][] = [
  ["tiktok.com", "tiktok"],
  ["youtube.com", "youtube"],
  ["youtu.be", "youtube"],
  ["instagram.com", "instagram"],
  ["instagr.am", "instagram"],
  ["vimeo.com", "vimeo"],
];

/** The site a link belongs to. The backend checks the link again before it opens anything. */
export function detectPlatform(link: string): Platform | null {
  const text = link.trim();
  let host: string;
  try {
    host = new URL(text.includes("://") ? text : `https://${text}`).hostname;
  } catch {
    return null;
  }
  return SITES.find(([site]) => host === site || host.endsWith(`.${site}`))?.[1] ?? null;
}
