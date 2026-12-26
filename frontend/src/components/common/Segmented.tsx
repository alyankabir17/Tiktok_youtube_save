import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

export const SLIDE = { duration: 0.18, ease: [0.22, 1, 0.36, 1] as const };

interface Props<T extends string> {
  /** Unique on the page, so the thumb slides inside its own track */
  id: string;
  label: string;
  value: T;
  options: Record<T, ReactNode>;
  onChange: (value: T) => void;
  disabled?: boolean;
  className?: string;
}

/** A slide switch: a raised thumb in a sunken track. */
export function Segmented<T extends string>({ id, label, value, options, onChange, disabled, className }: Props<T>) {
  return (
    <div role="group" aria-label={label} className={cn("well inline-flex rounded-xl p-1", className)}>
      {(Object.keys(options) as T[]).map((key) => (
        <button
          key={key}
          type="button"
          aria-pressed={value === key}
          disabled={disabled}
          onClick={() => onChange(key)}
          className={cn(
            "relative min-h-8 flex-1 whitespace-nowrap rounded-md px-3.5 text-sm font-semibold transition-colors disabled:opacity-50 pointer-coarse:min-h-11",
            value === key ? "text-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {value === key && <motion.span layoutId={id} className="cap absolute inset-0 rounded-md" transition={SLIDE} />}
          <span className="relative flex items-center justify-center gap-2 [&_svg]:size-4">{options[key]}</span>
        </button>
      ))}
    </div>
  );
}
