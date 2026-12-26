import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import { MAX_CROSSFADE } from "@/lib/remix/draft";

/** Applies while typing, but lets the box be empty for a moment. */
export function CrossfadeField({ value, onChange }: { value: number; onChange: (seconds: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((old) => (old !== "" && Number(old) === value ? old : String(value))), [value]);

  return (
    <label className="mt-3 flex items-center gap-2 text-sm text-muted-foreground">
      Crossfade to next song
      <Input
        type="number"
        min={0}
        max={MAX_CROSSFADE}
        step={0.5}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          if (e.target.value !== "") onChange(Number(e.target.value));
        }}
        onBlur={() => setText(String(value))}
        className="h-8 w-20 px-2 text-right text-sm tabular-nums text-foreground"
      />
      seconds
    </label>
  );
}
