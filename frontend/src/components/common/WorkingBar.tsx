import { motion } from "framer-motion";

/** Progress bar. Without a percent it only shows that work is going on; it never guesses. */
export function WorkingBar({ label, percent }: { label: string; percent?: number | null }) {
  const known = typeof percent === "number";
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={known ? percent : undefined}
      className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
    >
      {known ? (
        <motion.div
          className="h-full w-full origin-left rounded-full bg-primary"
          initial={false}
          animate={{ scaleX: percent / 100 }}
          transition={{ duration: 0.4, ease: "easeOut" }}
        />
      ) : (
        <div className="working-bar h-full w-1/3 rounded-full bg-primary" style={{ animation: "working-bar 1.4s ease-in-out infinite" }} />
      )}
    </div>
  );
}
