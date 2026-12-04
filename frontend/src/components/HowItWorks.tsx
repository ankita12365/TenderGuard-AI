/**
 * "ⓘ How this works" expandable panel.
 *
 * Appears next to each detector sub-score. Shows a concrete worked
 * example using real data already in the system — pulled as a prop
 * from the parent (so it stays accurate after a reseed).
 *
 * Expand/collapse uses Framer Motion height animation (not abrupt show/hide).
 */
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Info, ChevronDown } from "lucide-react";
import clsx from "clsx";
import { expandVariants } from "@/lib/motion";

export interface WorkedExample {
  title:       string;   // e.g. "Price Anomaly"
  mechanism:   string;   // 1-sentence explanation of the algorithm
  example:     string;   // concrete sentence with real numbers/names
  formula?:    string;   // optional formula string
}

interface Props {
  example: WorkedExample;
  className?: string;
}

export default function HowItWorks({ example, className }: Props) {
  const [open, setOpen] = useState(false);

  return (
    <div className={clsx("text-xs", className)}>
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-1.5 text-indigo-500 hover:text-indigo-700 dark:hover:text-indigo-300 font-semibold transition-colors"
      >
        <Info size={12} />
        How this works
        <motion.span animate={{ rotate: open ? 180 : 0 }} transition={{ duration: 0.2 }}>
          <ChevronDown size={12} />
        </motion.span>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            variants={expandVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            className="overflow-hidden"
          >
            <div className="mt-2 rounded-xl border border-indigo-100 dark:border-indigo-800/40
                            bg-indigo-50/70 dark:bg-indigo-900/20 p-3 space-y-2">
              <p className="font-bold text-indigo-700 dark:text-indigo-300">{example.title}</p>
              <p className="text-surface-600 dark:text-navy-300 leading-relaxed">
                <span className="font-semibold">Algorithm: </span>{example.mechanism}
              </p>
              {example.formula && (
                <code className="block bg-navy-900/10 dark:bg-navy-950/60 rounded-lg px-2.5 py-1.5
                                  text-indigo-700 dark:text-indigo-300 font-mono text-[11px]">
                  {example.formula}
                </code>
              )}
              <div className="rounded-lg border border-indigo-200 dark:border-indigo-700/50
                              bg-white dark:bg-navy-800/60 px-3 py-2">
                <p className="text-[11px] font-bold text-surface-400 uppercase tracking-wide mb-1">
                  Example from seeded data
                </p>
                <p className="text-surface-700 dark:text-navy-200 leading-relaxed">
                  {example.example}
                </p>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
