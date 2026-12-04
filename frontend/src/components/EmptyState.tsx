import { motion } from "framer-motion";
import type { ReactNode } from "react";

type Preset = "noTenders" | "noRisk" | "noRelations" | "noData" | "generic";

interface Props {
  preset?: Preset;
  icon?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}

const SVG_ILLUSTRATIONS: Record<Preset, ReactNode> = {
  noTenders: (
    <svg width="96" height="80" viewBox="0 0 96 80" fill="none" aria-hidden>
      <rect x="8" y="16" width="80" height="52" rx="6" fill="#EEF2FF" stroke="#C7D2FE" strokeWidth="1.5"/>
      <rect x="20" y="28" width="40" height="4" rx="2" fill="#A5B4FC"/>
      <rect x="20" y="38" width="56" height="3" rx="1.5" fill="#C7D2FE"/>
      <rect x="20" y="46" width="48" height="3" rx="1.5" fill="#C7D2FE"/>
      <circle cx="76" cy="20" r="12" fill="#6366F1"/>
      <path d="M71 20h10M76 15v10" stroke="white" strokeWidth="2" strokeLinecap="round"/>
    </svg>
  ),
  noRisk: (
    <svg width="96" height="80" viewBox="0 0 96 80" aria-hidden>
      <circle cx="48" cy="38" r="28" fill="#ECFDF5" stroke="#A7F3D0" strokeWidth="1.5"/>
      <path d="M34 38l9 9 19-18" stroke="#10B981" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" fill="none"/>
    </svg>
  ),
  noRelations: (
    <svg width="96" height="80" viewBox="0 0 96 80" aria-hidden>
      <circle cx="24" cy="40" r="14" fill="#EEF2FF" stroke="#C7D2FE" strokeWidth="1.5"/>
      <circle cx="72" cy="40" r="14" fill="#EEF2FF" stroke="#C7D2FE" strokeWidth="1.5"/>
      <path d="M38 40h20" stroke="#C7D2FE" strokeWidth="1.5" strokeDasharray="3 3"/>
      <path d="M48 35v10M43 40h10" stroke="#94A3B8" strokeWidth="1.5" strokeLinecap="round"/>
    </svg>
  ),
  noData: (
    <svg width="96" height="80" viewBox="0 0 96 80" aria-hidden>
      <rect x="12" y="20" width="72" height="44" rx="6" fill="#F1F5F9" stroke="#E2E8F0" strokeWidth="1.5"/>
      <path d="M24 52l16-16 12 12 8-8 12 12" stroke="#CBD5E1" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" fill="none"/>
      <circle cx="48" cy="36" r="5" fill="#E2E8F0"/>
    </svg>
  ),
  generic: (
    <svg width="96" height="80" viewBox="0 0 96 80" aria-hidden>
      <rect x="20" y="14" width="56" height="52" rx="6" fill="#F8FAFC" stroke="#E2E8F0" strokeWidth="1.5"/>
      <rect x="32" y="26" width="32" height="4" rx="2" fill="#E2E8F0"/>
      <rect x="32" y="36" width="24" height="3" rx="1.5" fill="#E2E8F0"/>
      <rect x="32" y="44" width="28" height="3" rx="1.5" fill="#E2E8F0"/>
    </svg>
  ),
};

export default function EmptyState({ preset = "generic", icon, title, description, action }: Props) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="flex flex-col items-center justify-center py-16 px-6 text-center"
    >
      <motion.div
        initial={{ scale: 0.6, opacity: 0, y: 10 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        transition={{ type: "spring", stiffness: 260, damping: 18, delay: 0.05 }}
        className="mb-4"
      >
        {icon
          ? (
            <motion.span
              className="text-5xl"
              animate={{ y: [0, -6, 0] }}
              transition={{ repeat: Infinity, duration: 2.5, ease: "easeInOut" }}
              aria-hidden
            >
              {icon}
            </motion.span>
          )
          : (
            <motion.div
              animate={{ y: [0, -5, 0] }}
              transition={{ repeat: Infinity, duration: 3, ease: "easeInOut" }}
            >
              {SVG_ILLUSTRATIONS[preset]}
            </motion.div>
          )
        }
      </motion.div>

      <motion.h3
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.12, duration: 0.3 }}
        className="text-sm font-bold text-surface-700 dark:text-navy-200"
      >
        {title}
      </motion.h3>

      {description && (
        <motion.p
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.18, duration: 0.3 }}
          className="mt-1.5 text-xs text-surface-500 dark:text-navy-400 max-w-xs leading-relaxed"
        >
          {description}
        </motion.p>
      )}

      {action && (
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.26, type: "spring", stiffness: 260 }}
          className="mt-5"
        >
          {action}
        </motion.div>
      )}
    </motion.div>
  );
}
