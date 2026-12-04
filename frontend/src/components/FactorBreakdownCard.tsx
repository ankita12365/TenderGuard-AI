import { motion } from "framer-motion";
import clsx from "clsx";
import type { ExplanationResult } from "@/types";
import { fadeUp, staggerContainer } from "@/lib/motion";

interface Props { explanation: ExplanationResult }

const FACTOR_ICONS: Record<string, string> = {
  price_anomaly:   "💰",
  repeated_winner: "🔄",
  vendor_relation: "🔗",
  bid_rotation:    "🔁",
  cover_bidding:   "🛡️",
  complementary_bidding: "🤝",
  vendor_emergence: "📈",
};

const BAR_COLORS = [
  "bg-indigo-500",
  "bg-indigo-400",
  "bg-indigo-300",
];

// Summary sentence border colour keyed on composite score
function alertClass(score: number) {
  if (score >= 76) return "border-l-4 border-risk-critical bg-risk-criticalBg text-risk-criticalDark";
  if (score >= 51) return "border-l-4 border-risk-high bg-risk-highBg text-risk-highDark";
  if (score >= 26) return "border-l-4 border-risk-medium bg-risk-mediumBg text-risk-mediumDark";
  return "border-l-4 border-risk-low bg-risk-lowBg text-risk-lowDark";
}

function alertIcon(score: number) {
  if (score >= 76) return "🚨";
  if (score >= 51) return "⚠️";
  if (score >= 26) return "🔔";
  return "✅";
}

export default function FactorBreakdownCard({ explanation }: Props) {
  const { summary_sentence, factor_breakdown, composite_score } = explanation;

  return (
    <div className="space-y-5">
      {/* Summary sentence */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className={clsx(
          "rounded-xl px-4 py-3 text-sm font-semibold leading-relaxed",
          alertClass(composite_score),
        )}
      >
        <span className="mr-2" aria-hidden>{alertIcon(composite_score)}</span>
        {summary_sentence}
      </motion.div>


      {/* Factor bars */}
      <motion.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="space-y-4"
      >
        {factor_breakdown.map((f, i) => (
          <motion.div key={f.factor} custom={i} variants={fadeUp} className="space-y-1.5">

            {/* Row header */}
            <div className="flex items-center justify-between text-xs">
              <span className="flex items-center gap-2 font-semibold text-surface-700 dark:text-navy-200">
                <span aria-hidden className="text-base leading-none">{FACTOR_ICONS[f.factor] ?? "📊"}</span>
                {f.label}
                {f.is_primary && (
                  <span className="px-1.5 py-0.5 rounded-md text-[10px] bg-indigo-100 text-indigo-700 font-bold uppercase tracking-wide dark:bg-indigo-900/40 dark:text-indigo-300">
                    Top Factor
                  </span>
                )}
              </span>
              <span className="tabular-nums text-surface-500 dark:text-navy-400 font-data">
                {f.sub_score.toFixed(1)}
                <span className="text-surface-400 mx-1">×</span>
                {(f.weight * 100).toFixed(0)}%
                <span className="text-surface-400 mx-1">=</span>
                <strong className="text-surface-700 dark:text-navy-200 ml-0.5">
                  {f.contribution.toFixed(1)} pts
                </strong>
              </span>
            </div>

            {/* Animated bar */}
            <div
              className="h-2 rounded-full bg-surface-100 dark:bg-navy-700 overflow-hidden"
              role="progressbar"
              aria-valuenow={f.sub_score}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <motion.div
                className={clsx("h-full rounded-full", BAR_COLORS[i] ?? "bg-indigo-200")}
                initial={{ width: "0%" }}
                animate={{ width: `${Math.min(f.sub_score, 100)}%` }}
                transition={{ duration: 0.75, ease: "easeOut", delay: 0.1 + i * 0.08 }}
              />
            </div>

            {/* Description */}
            <p className="text-[12px] text-surface-500 dark:text-navy-400 leading-relaxed pl-0.5">
              {f.description}
            </p>
          </motion.div>
        ))}
      </motion.div>

      {/* Weight footnote */}
      <div className="pt-3 border-t border-surface-100 dark:border-navy-700">
        <p className="text-[11px] text-surface-400 dark:text-navy-500">
          Weights configured as:{" "}
          {factor_breakdown.map((f, i) => (
            <span key={f.factor}>
              {i > 0 && " · "}
              <span className="font-semibold text-surface-500">
                {f.label}
              </span>{" "}
              {(f.weight * 100).toFixed(0)}%
            </span>
          ))}
        </p>
      </div>
    </div>
  );
}
