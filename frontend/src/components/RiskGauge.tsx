/**
 * Animated semicircular gauge — arc fills from 0 to score on mount.
 */
import { useEffect } from "react";
import { motion, useMotionValue, animate } from "framer-motion";
import type { RiskCategory } from "@/types";

interface Props {
  score: number;       // 0–100
  category: RiskCategory;
  size?: number;
}

const COLOR: Record<RiskCategory, string> = {
  low:      "#10B981",
  medium:   "#F59E0B",
  high:     "#F97316",
  critical: "#EF4444",
};

const LABEL: Record<RiskCategory, string> = {
  low: "Low Risk", medium: "Medium Risk",
  high: "High Risk", critical: "Critical Risk",
};

function arcPath(cx: number, cy: number, r: number, startDeg: number, endDeg: number) {
  const toRad = (d: number) => (d * Math.PI) / 180;
  const x1 = cx + r * Math.cos(toRad(startDeg));
  const y1 = cy + r * Math.sin(toRad(startDeg));
  const x2 = cx + r * Math.cos(toRad(endDeg));
  const y2 = cy + r * Math.sin(toRad(endDeg));
  const large = endDeg - startDeg > 180 ? 1 : 0;
  return `M ${x1} ${y1} A ${r} ${r} 0 ${large} 1 ${x2} ${y2}`;
}

export default function RiskGauge({ score, category, size = 200 }: Props) {
  const color     = COLOR[category];
  const sw        = size * 0.085;        // stroke width
  const r         = size / 2 - sw - 4;  // radius
  const cx        = size / 2;
  const cy        = size * 0.54;

  // Arc spans 210° starting at 165° (bottom-left to bottom-right)
  const startDeg  = 165;
  const totalDeg  = 210;
  const bgEnd     = startDeg + totalDeg;

  const motionScore = useMotionValue(0);
  useEffect(() => {
    const ctrl = animate(motionScore, score, { duration: 1.1, ease: "easeOut" });
    return ctrl.stop;
  }, [score, motionScore]);

  // We draw two arcs: static background + animated fill overlay
  const bgPath  = arcPath(cx, cy, r, startDeg, bgEnd);

  return (
    <div className="flex flex-col items-center gap-2">
      <svg
        width={size} height={size * 0.7}
        viewBox={`0 0 ${size} ${size * 0.7}`}
        role="img"
        aria-label={`Risk score: ${score.toFixed(0)} out of 100`}
        className="overflow-visible"
      >
        {/* Background arc */}
        <path
          d={bgPath}
          fill="none"
          stroke="#E2E8F0"
          strokeWidth={sw}
          strokeLinecap="round"
          className="dark:stroke-navy-700"
        />

        {/* Animated fill arc using motion */}
        <motion.path
          d={bgPath}
          fill="none"
          stroke={color}
          strokeWidth={sw}
          strokeLinecap="round"
          strokeDasharray={`${Math.PI * r * (totalDeg / 180)} ${Math.PI * r * 2}`}
          initial={{ pathLength: 0, opacity: 0 }}
          animate={{ pathLength: score / 100, opacity: 1 }}
          transition={{ duration: 1.1, ease: "easeOut" }}
          style={{ transformOrigin: `${cx}px ${cy}px` }}
        />

        {/* Score number */}
        <text
          x={cx} y={cy + 6}
          textAnchor="middle"
          fontSize={size * 0.23}
          fontWeight="800"
          fill={color}
          fontFamily="JetBrains Mono, monospace"
        >
          {score.toFixed(0)}
        </text>
        <text
          x={cx} y={cy + size * 0.15}
          textAnchor="middle"
          fontSize={size * 0.09}
          fill="#94A3B8"
          fontFamily="Manrope, sans-serif"
        >
          / 100
        </text>
      </svg>

      <div className="text-center">
        <p className="text-[11px] font-bold text-surface-400 uppercase tracking-widest">
          {LABEL[category]}
        </p>
      </div>
    </div>
  );
}
