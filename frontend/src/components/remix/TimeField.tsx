import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import { formatTime, parseTime } from "@/lib/remix/draft";

interface Props {
  label: string;
  describedBy: string;
  value: number;
  onCommit: (seconds: number) => void;
}

/** A time such as 1:05.5. Applies on Enter or when leaving the field. */
export function TimeField({ label, describedBy, value, onCommit }: Props) {
  const [text, setText] = useState(formatTime(value, true));
  useEffect(() => setText(formatTime(value, true)), [value]);

  const commit = () => {
    const seconds = parseTime(text);
    if (seconds !== null) onCommit(seconds);
    setText(formatTime(value, true)); // corrected by the effect if the value changes
  };

  return (
    <label className="flex items-center gap-2 text-sm text-muted-foreground">
      {label}
      <Input
        value={text}
        inputMode="decimal"
        aria-label={`${label}, ${describedBy}`}
        onChange={(e) => setText(e.target.value)}
        onFocus={(e) => e.target.select()}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === "Enter") commit();
          const step = e.key === "ArrowUp" ? 0.1 : e.key === "ArrowDown" ? -0.1 : 0;
          if (step && !e.altKey) {
            e.preventDefault();
            onCommit(value + step * (e.shiftKey ? 50 : 1));
          }
        }}
        className="h-8 w-20 px-2 text-right text-sm tabular-nums text-foreground"
      />
    </label>
  );
}
