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
  ["youtube-nocookie.com", "youtube"],
  ["instagram.com", "instagram"],
  ["instagr.am", "instagram"],
  ["vimeo.com", "vimeo"],
];

/** The link inside a pasted text. Apps can copy a whole sentence around it. */
export const findLink = (text: string) => (/\s/.test(text.trim()) && text.match(/https?:\/\/\S+/i)?.[0]) || text;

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
