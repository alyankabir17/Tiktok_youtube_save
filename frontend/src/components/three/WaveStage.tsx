import { useEffect, useRef, useState } from "react";
import { Signal } from "@/components/common/Signal";
import type { SignalState } from "@/lib/wave-shape";
import { cn } from "@/lib/utils";
import type { WaveScene } from "./wave-scene";

/** Three is large, so it loads once the page has settled. */
function whenIdle(run: () => void): () => void {
  if ("requestIdleCallback" in window) {
    const id = requestIdleCallback(run, { timeout: 2000 });
    return () => cancelIdleCallback(id);
  }
  const id = setTimeout(run, 300);
  return () => clearTimeout(id);
}

/** The waveform in 3D. The flat one shows first, and stays if 3D isn't available. Decoration only. */
export function WaveStage({ state = "idle", className }: { state?: SignalState; className?: string }) {
  const box = useRef<HTMLDivElement>(null);
  const holder = useRef<HTMLDivElement>(null);
  const scene = useRef<WaveScene | null>(null);
  const latest = useRef(state);
  latest.current = state;
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let gone = false;
    let stop = () => {};
    const cancel = whenIdle(async () => {
      try {
        const { createWaveScene } = await import("./wave-scene");
        if (gone || !box.current || !holder.current) return;
        const canvas = document.createElement("canvas"); // a fresh one, because a used one can't be drawn on again
        canvas.className = "h-full w-full";
        holder.current.append(canvas);
        const still = matchMedia("(prefers-reduced-motion: reduce)");
        const made = createWaveScene(canvas, still.matches, () => setReady(true), () => setReady(false));
        scene.current = made;
        made.setState(latest.current);

        let onScreen = true;
        const update = () => made.setVisible(onScreen && !document.hidden);
        const watcher = new IntersectionObserver(([entry]) => {
          onScreen = entry.isIntersecting;
          update();
        });
        watcher.observe(canvas);
        const sizer = new ResizeObserver(() => made.resize());
        sizer.observe(canvas);
        const area = box.current.closest<HTMLElement>("[data-wave-area]") ?? box.current;
        const move = (e: PointerEvent) => {
          if (e.pointerType !== "mouse") return;
          const { left, top, width, height } = canvas.getBoundingClientRect();
          made.point(Math.min(1, Math.max(0, (e.clientX - left) / width)), Math.min(1, Math.max(0, (e.clientY - top) / height)));
        };
        const leave = () => made.point(null);
        area.addEventListener("pointermove", move);
        area.addEventListener("pointerleave", leave);
        document.addEventListener("visibilitychange", update);
        stop = () => {
          watcher.disconnect();
          sizer.disconnect();
          area.removeEventListener("pointermove", move);
          area.removeEventListener("pointerleave", leave);
          document.removeEventListener("visibilitychange", update);
          made.dispose();
          canvas.remove();
          scene.current = null;
        };
      } catch {
        // No WebGL or the file could not load: the flat waveform stays
        holder.current?.replaceChildren();
      }
    });
    return () => {
      gone = true;
      cancel();
      stop();
      setReady(false);
    };
  }, []);

  useEffect(() => scene.current?.setState(state), [state]);

  return (
    <div ref={box} aria-hidden className={cn("relative overflow-hidden", className)}>
      <Signal state={ready ? "idle" : state} className={cn("absolute inset-x-[4%] bottom-[14%] h-[62%] items-end transition-opacity duration-300", ready && "opacity-0")} />
      <div ref={holder} className={cn("absolute inset-0 transition-opacity duration-300", !ready && "opacity-0")} />
    </div>
  );
}
