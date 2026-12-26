import { cn } from "@/lib/utils";
import { waveShape, type SignalState } from "@/lib/wave-shape";

const COUNT = 88;
const BARS = waveShape(COUNT).map((height) => Math.round(height * 100));

/** Decorative waveform that mirrors what the app is doing. The words beside it carry the status. */
export function Signal({ state = "idle", className }: { state?: SignalState; className?: string }) {
  return (
    <div aria-hidden className={cn("flex h-16 items-center gap-[3px] overflow-hidden", className)}>
      {BARS.map((height, i) => (
        <span
          key={i}
          className={cn(
            "signal-bar min-w-0 flex-1 rounded-full transition-colors duration-300",
            state === "idle" && !(i > COUNT * 0.48 && i < COUNT * 0.64) ? "bg-input/45" : "bg-primary",
            i % 2 === 1 && "max-sm:hidden",
          )}
          style={{
            height: `${height}%`,
            transitionDelay: state === "done" ? `${i * 5}ms` : "0ms",
            animation:
              state === "working"
                ? `signal-work 1.1s ease-in-out ${(i % 22) * 50}ms infinite`
                : `signal-in 500ms cubic-bezier(0.22, 1, 0.36, 1) ${Math.abs(i - COUNT / 2) * 5}ms backwards`,
          }}
        />
      ))}
    </div>
  );
}
