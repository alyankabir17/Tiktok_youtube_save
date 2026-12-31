import type { FormEvent, RefObject } from "react";
import { AlertCircle, Clipboard } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useLocation } from "wouter";
import { detectPlatform, findLink, PLATFORM_NAMES, type Platform } from "@/lib/utils/url-validator";

interface Props {
  ref: RefObject<HTMLInputElement | null>;
  platform: Platform;
  url: string;
  onChange: (url: string) => void;
  onSubmit: () => void | Promise<void>;
  loading?: boolean;
  error?: string | null;
}

export function UrlInput({ ref, platform, url, onChange, onSubmit, loading, error }: Props) {
  const [, navigate] = useLocation();

  const handleChange = (text: string) => {
    const value = findLink(text);
    onChange(value);
    const detected = detectPlatform(value);
    if (detected && detected !== platform) navigate(`/${detected}`, { state: { url: value } }); // each site has its own page
  };

  const handlePaste = async () => {
    try {
      handleChange(await navigator.clipboard.readText());
      ref.current?.focus();
    } catch {
      // The browser may not allow reading the clipboard
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await onSubmit();
  };

  return (
    <form onSubmit={handleSubmit} className="w-full" noValidate>
      <div className="field flex items-center gap-2 rounded-xl p-2 pb-3 transition-colors focus-within:border-primary focus-within:outline-2 focus-within:outline-primary">
        <input
          ref={ref}
          type="url"
          inputMode="url"
          aria-label={`${PLATFORM_NAMES[platform]} link`}
          aria-invalid={!!error}
          aria-describedby={error ? "link-error" : undefined}
          autoComplete="off"
          value={url}
          onChange={(e) => handleChange(e.target.value)}
          placeholder={`Paste ${platform === "instagram" ? "an" : "a"} ${PLATFORM_NAMES[platform]} link`}
          className="h-12 min-w-0 flex-1 bg-transparent px-3 text-base outline-none placeholder:text-muted-foreground"
        />
        <Button type="button" variant="outline" size="lg" onClick={handlePaste} className="mr-1 hidden px-4 sm:inline-flex">
          <Clipboard />
          Paste
        </Button>
        <Button type="submit" size="lg" disabled={loading || !url.trim()} className="shrink-0">
          {loading ? "Reading…" : "Get video"}
        </Button>
      </div>
      {error && (
        <p id="link-error" role="alert" className="mt-3 flex items-start gap-2 text-sm text-destructive">
          <AlertCircle aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
          {error}
        </p>
      )}
    </form>
  );
}
