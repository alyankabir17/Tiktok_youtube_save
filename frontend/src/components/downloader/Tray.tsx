import { useRef, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { calmScroll } from "@/lib/utils/calm-scroll";

/** Slides out from under the device above it. Stays out while its content changes. */
export function Tray({ name, children }: { name: string | null; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <AnimatePresence initial={false}>
      {name && (
        <motion.div
          key="tray"
          ref={box}
          onAnimationComplete={() => calmScroll(box.current, "nearest")}
          initial={{ height: 0 }}
          animate={{ height: "auto" }}
          exit={{ height: 0 }}
          transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
          className="-mx-3 overflow-hidden px-6 md:px-10"
        >
          <motion.div
            initial={{ y: "-60%" }}
            animate={{ y: 0 }}
            exit={{ y: "-60%" }}
            transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
            className="pb-10"
          >
            <div className="panel rounded-t-none border-t-0 p-4 pt-7 shadow-[inset_0_10px_12px_-8px_rgb(18_33_31/0.28),0_3px_0_hsl(180_10%_74%),10px_22px_30px_-18px_rgb(18_33_31/0.3)] md:p-6 md:pt-9">
              {children}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
