import type { Variants } from "framer-motion";

// ── Direction-aware page transitions (blur + slide + scale) ──────────────────
export function makePageVariants(dir: 1 | -1 | 0 = 1): Variants {
  const xIn  = dir === 1 ? 32 : dir === -1 ? -32 : 0;
  const xOut = dir === 1 ? -20 : dir === -1 ? 20 : 0;
  const yIn  = dir === 0 ? 14 : 0;
  return {
    hidden: {
      opacity: 0, x: xIn, y: yIn,
      scale: dir === 0 ? 0.97 : 0.99,
      filter: "blur(4px)",
    },
    visible: {
      opacity: 1, x: 0, y: 0, scale: 1,
      filter: "blur(0px)",
      transition: { duration: 0.3, ease: [0.22, 0.03, 0.26, 1] as const },
    },
    exit: {
      opacity: 0, x: xOut, y: dir === 0 ? -8 : 0, scale: 0.98,
      filter: "blur(3px)",
      transition: { duration: 0.2, ease: "easeIn" },
    },
  };
}

export const pageVariants: Variants = makePageVariants(1);

// ── Stagger containers ────────────────────────────────────────────────────────
export const staggerContainer: Variants = {
  hidden:  {},
  visible: { transition: { staggerChildren: 0.055, delayChildren: 0.05 } },
};

export const staggerFast: Variants = {
  hidden:  {},
  visible: { transition: { staggerChildren: 0.03 } },
};

// ── Card / list-item (fade + slide + scale) ──────────────────────────────────
export const fadeUp: Variants = {
  hidden:  { opacity: 0, y: 18, scale: 0.96 },
  visible: (i: number = 0) => ({
    opacity: 1, y: 0, scale: 1,
    transition: { delay: i * 0.05, duration: 0.28, ease: [0.22, 0.03, 0.26, 1] },
  }),
};

// ── Flip in (3D card reveal) ─────────────────────────────────────────────────
export const flipIn: Variants = {
  hidden:  { opacity: 0, rotateY: 25, scale: 0.9 },
  visible: (i: number = 0) => ({
    opacity: 1, rotateY: 0, scale: 1,
    transition: { delay: i * 0.07, duration: 0.45, ease: [0.22, 0.03, 0.26, 1] },
  }),
};

// ── Slide from left ──────────────────────────────────────────────────────────
export const slideLeft: Variants = {
  hidden:  { opacity: 0, x: -30 },
  visible: (i: number = 0) => ({
    opacity: 1, x: 0,
    transition: { delay: i * 0.06, duration: 0.3, ease: "easeOut" },
  }),
};

// ── Slide from bottom ────────────────────────────────────────────────────────
export const slideUp: Variants = {
  hidden:  { opacity: 0, y: 30 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: [0.22, 0.03, 0.26, 1] } },
  exit:    { opacity: 0, y: 30, transition: { duration: 0.25, ease: "easeIn" } },
};

// ── Table rows ────────────────────────────────────────────────────────────────
export const rowVariants: Variants = {
  hidden:  { opacity: 0, x: -12, scale: 0.98 },
  visible: (i: number = 0) => ({
    opacity: 1, x: 0, scale: 1,
    transition: { delay: i * 0.025, duration: 0.22, ease: "easeOut" },
  }),
};

// ── Badge scale-in ────────────────────────────────────────────────────────────
export const scaleIn: Variants = {
  hidden:  { scale: 0.6, opacity: 0 },
  visible: {
    scale: 1, opacity: 1,
    transition: { type: "spring", stiffness: 380, damping: 18 },
  },
};

// ── Glow pulse (repeated box-shadow) ─────────────────────────────────────────
export const glowPulse = (color: string) => ({
  animate: {
    boxShadow: [
      `0 0 8px 2px ${color}33`,
      `0 0 22px 6px ${color}77`,
      `0 0 8px 2px ${color}33`,
    ],
  },
  transition: { repeat: Infinity, duration: 2.5, ease: "easeInOut" },
});

// ── Shake (error) ─────────────────────────────────────────────────────────────
export const shakeVariant: Variants = {
  hidden:  { x: 0 },
  visible: {
    x: [0, -8, 8, -5, 5, -2, 2, 0],
    transition: { duration: 0.5, ease: "easeInOut" },
  },
};

// ── Spring press (button) ─────────────────────────────────────────────────────
export const pressSpring = {
  whileTap:  { scale: 0.95 },
  transition: { type: "spring" as const, stiffness: 400, damping: 22 },
};

// ── Sidebar indicator ─────────────────────────────────────────────────────────
export const indicatorSpring = { type: "spring" as const, stiffness: 380, damping: 32 };

// ── Expand / collapse panel ───────────────────────────────────────────────────
export const expandVariants: Variants = {
  hidden:  { height: 0, opacity: 0 },
  visible: {
    height: "auto", opacity: 1,
    transition: { height: { duration: 0.28, ease: "easeOut" }, opacity: { duration: 0.2, delay: 0.06 } },
  },
  exit: {
    height: 0, opacity: 0,
    transition: { height: { duration: 0.2, ease: "easeIn" }, opacity: { duration: 0.12 } },
  },
};

// ── Leaderboard bar race ──────────────────────────────────────────────────────
export const barRace = (pct: number, delay: number) => ({
  initial:  { width: "0%", scaleX: 0 },
  animate:  {
    width: `${pct}%`, scaleX: 1,
    transition: { delay, duration: 0.9, ease: [0.22, 0.03, 0.26, 1] },
  },
});

// ── Chart line draw (used on SVG path) ───────────────────────────────────────
export const lineDraw: Variants = {
  hidden:  { pathLength: 0, opacity: 0 },
  visible: { pathLength: 1, opacity: 1,
             transition: { pathLength: { duration: 1.2, ease: "easeOut" }, opacity: { duration: 0.3 } } },
};

// ── Heatmap cell ─────────────────────────────────────────────────────────────
export const heatCell = (rowIdx: number, colIdx: number): Variants => ({
  hidden:  { scale: 0.6, opacity: 0 },
  visible: {
    scale: 1, opacity: 1,
    transition: { delay: rowIdx * 0.05 + colIdx * 0.02, duration: 0.22, ease: "easeOut" },
  },
});

// ── Toast physics ─────────────────────────────────────────────────────────────
export const toastIn: Variants = {
  hidden:  { x: 80, opacity: 0, scale: 0.92 },
  visible: { x: 0,  opacity: 1, scale: 1,
             transition: { type: "spring", stiffness: 340, damping: 26 } },
  exit:    { x: 80, opacity: 0, scale: 0.9,
             transition: { duration: 0.18, ease: "easeIn" } },
};

// ── whileInView helper (scroll reveal) ───────────────────────────────────────
export const inViewFadeUp = {
  initial: { opacity: 0, y: 24, scale: 0.97 },
  whileInView: { opacity: 1, y: 0, scale: 1 },
  viewport: { once: true, amount: 0.2 },
  transition: { duration: 0.5, ease: [0.22, 0.03, 0.26, 1] as const },
};

// ── Shared-element layout IDs ─────────────────────────────────────────────────
export const layoutId = {
  riskBadge:  (id: number) => `risk-badge-${id}`,
  riskGauge:  (id: number) => `risk-gauge-${id}`,
  tenderCard: (id: number) => `tender-card-${id}`,
};
