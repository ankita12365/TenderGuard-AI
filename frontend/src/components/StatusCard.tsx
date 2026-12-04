import { useEffect, useRef } from "react";
import { motion, useMotionValue, useTransform, animate } from "framer-motion";
import clsx from "clsx";
import { fadeUp } from "@/lib/motion";

interface Props {
  title: string;
  value: string | number;
  icon?: React.ReactNode;
  variant?: "default" | "success" | "warning" | "danger" | "info";
  subtitle?: string;
  index?: number;
}

const STYLES: Record<string, { border: string; bg: string; value: string; icon: string; glow: string }> = {
  default: {
    border: "border-surface-200",
    bg:     "bg-white",
    value:  "text-surface-900",
    icon:   "bg-indigo-50 text-indigo-600",
    glow:   "rgba(99,102,241,0.3)",
  },
  success: {
    border: "border-risk-lowRing",
    bg:     "bg-risk-lowBg",
    value:  "text-risk-lowDark",
    icon:   "bg-risk-lowBg text-risk-low",
    glow:   "rgba(16,185,129,0.3)",
  },
  warning: {
    border: "border-risk-mediumRing",
    bg:     "bg-risk-mediumBg",
    value:  "text-risk-mediumDark",
    icon:   "bg-risk-mediumBg text-risk-medium",
    glow:   "rgba(245,158,11,0.3)",
  },
  danger: {
    border: "border-risk-criticalRing",
    bg:     "bg-risk-criticalBg",
    value:  "text-risk-criticalDark",
    icon:   "bg-risk-criticalBg text-risk-critical",
    glow:   "rgba(239,68,68,0.35)",
  },
  info: {
    border: "border-indigo-200",
    bg:     "bg-indigo-50",
    value:  "text-indigo-700",
    icon:   "bg-indigo-100 text-indigo-600",
    glow:   "rgba(99,102,241,0.25)",
  },
};

function AnimatedNumber({ value }: { value: number }) {
  const motionVal = useMotionValue(0);
  const rounded   = useTransform(motionVal, v => Math.round(v).toLocaleString());
  const ref       = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const ctrl = animate(motionVal, value, { duration: 1, ease: "easeOut" });
    return ctrl.stop;
  }, [value, motionVal]);
  return <motion.span ref={ref}>{rounded}</motion.span>;
}

export default function StatusCard({
  title, value, icon, variant = "default", subtitle, index = 0,
}: Props) {
  const s = STYLES[variant] ?? STYLES.default;
  const isNumber = typeof value === "number";

  return (
    <motion.div
      custom={index}
      variants={fadeUp}
      initial="hidden"
      animate="visible"
      whileHover={{
        y: -5,
        boxShadow: `0 12px 32px ${s.glow}`,
        transition: { duration: 0.2 },
      }}
      className={clsx(
        "rounded-2xl border shadow-card p-5 flex items-start gap-4 cursor-default",
        s.border, s.bg,
        "dark:bg-navy-800 dark:border-navy-700",
      )}
    >
      {icon && (
        <motion.div
          className={clsx("w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 text-xl", s.icon)}
          initial={{ scale: 0, rotate: -20 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ delay: index * 0.05 + 0.15, type: "spring", stiffness: 300, damping: 18 }}
          whileHover={{ rotate: [0, -10, 10, 0], transition: { duration: 0.4 } }}
        >
          {icon}
        </motion.div>
      )}
      <div className="min-w-0">
        <p className="label">{title}</p>
        <p className={clsx("text-2xl font-extrabold mt-0.5 tabular-nums font-data", s.value)}>
          {isNumber ? <AnimatedNumber value={value as number} /> : value}
        </p>
        {subtitle && (
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: index * 0.05 + 0.3 }}
            className="text-xs text-surface-400 mt-0.5"
          >
            {subtitle}
          </motion.p>
        )}
      </div>
    </motion.div>
  );
}
