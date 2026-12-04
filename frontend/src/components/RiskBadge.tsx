import { motion } from "framer-motion";
import clsx from "clsx";
import type { RiskCategory } from "@/types";
import { scaleIn } from "@/lib/motion";

interface Props {
  level: RiskCategory;
  score?: number;
  size?: "sm" | "md" | "lg";
  showScore?: boolean;
  animate?: boolean;
}

const CFG: Record<RiskCategory, {
  label: string; dot: string; text: string;
  ring: string; bg: string; glow: boolean; glowColor: string;
}> = {
  low: {
    label: "Low", glow: false, glowColor: "#10b981",
    dot:  "bg-risk-low",
    text: "text-risk-lowDark",
    ring: "ring-risk-lowRing",
    bg:   "bg-risk-lowBg",
  },
  medium: {
    label: "Medium", glow: false, glowColor: "#f59e0b",
    dot:  "bg-risk-medium",
    text: "text-risk-mediumDark",
    ring: "ring-risk-mediumRing",
    bg:   "bg-risk-mediumBg",
  },
  high: {
    label: "High", glow: false, glowColor: "#f97316",
    dot:  "bg-risk-high",
    text: "text-risk-highDark",
    ring: "ring-risk-highRing",
    bg:   "bg-risk-highBg",
  },
  critical: {
    label: "Critical", glow: true, glowColor: "#ef4444",
    dot:  "bg-risk-critical",
    text: "text-risk-criticalDark",
    ring: "ring-risk-criticalRing",
    bg:   "bg-risk-criticalBg",
  },
};

const SIZE: Record<string, string> = {
  sm: "text-[11px] px-2 py-0.5 gap-1",
  md: "text-xs px-2.5 py-1 gap-1.5",
  lg: "text-sm px-3 py-1.5 gap-2",
};

const DOT_SIZE: Record<string, string> = {
  sm: "w-1.5 h-1.5", md: "w-2 h-2", lg: "w-2.5 h-2.5",
};

export default function RiskBadge({
  level, score, size = "md", showScore = false, animate = true,
}: Props) {
  const cfg = CFG[level] ?? CFG.low;

  const badge = (
    <motion.span
      className={clsx(
        "inline-flex items-center rounded-full font-bold ring-1 select-none",
        cfg.bg, cfg.text, cfg.ring,
        SIZE[size],
      )}
      whileHover={{ scale: 1.08, transition: { duration: 0.15 } }}
      animate={cfg.glow ? {
        boxShadow: [
          `0 0 4px 1px ${cfg.glowColor}44`,
          `0 0 12px 4px ${cfg.glowColor}88`,
          `0 0 4px 1px ${cfg.glowColor}44`,
        ],
      } : {}}
      transition={cfg.glow ? { repeat: Infinity, duration: 1.8, ease: "easeInOut" } : {}}
    >
      <motion.span
        className={clsx("rounded-full flex-shrink-0", cfg.dot, DOT_SIZE[size])}
        animate={cfg.glow ? { opacity: [1, 0.3, 1], scale: [1, 1.3, 1] } : {}}
        transition={cfg.glow ? { repeat: Infinity, duration: 1.4 } : {}}
      />
      {cfg.label}
      {showScore && score !== undefined && (
        <span className={clsx("opacity-60 font-data", size === "sm" ? "text-[10px]" : "text-xs")}>
          {(score * 100).toFixed(0)}
        </span>
      )}
    </motion.span>
  );

  if (!animate) return badge;

  return (
    <motion.span
      variants={scaleIn}
      initial="hidden"
      animate="visible"
      style={{ display: "inline-flex" }}
    >
      {badge}
    </motion.span>
  );
}
