/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      fontFamily: {
        sans:  ["Manrope", "Inter", "system-ui", "sans-serif"],
        mono:  ["JetBrains Mono", "Fira Code", "ui-monospace", "monospace"],
      },
      colors: {
        // Deep navy base — dark sidebar, dark headers
        navy: {
          950: "#04080F",
          900: "#0B1120",
          800: "#111827",
          700: "#1A2235",
          600: "#243049",
          500: "#2E3D5C",
          400: "#3D5278",
          300: "#5B72A0",
          200: "#8499C2",
          100: "#BAC6DE",
          50:  "#EEF1F8",
        },
        // Electric indigo primary accent
        indigo: {
          950: "#1E1B4B",
          900: "#312E81",
          800: "#3730A3",
          700: "#4338CA",
          600: "#4F46E5",
          500: "#6366F1",
          400: "#818CF8",
          300: "#A5B4FC",
          200: "#C7D2FE",
          100: "#E0E7FF",
          50:  "#EEF2FF",
        },
        // Risk language — used everywhere badges, gauges, charts
        risk: {
          low:         "#10B981",  // emerald-500
          lowDark:     "#059669",
          lowBg:       "#ECFDF5",
          lowRing:     "#A7F3D0",
          medium:      "#F59E0B",  // amber-500
          mediumDark:  "#D97706",
          mediumBg:    "#FFFBEB",
          mediumRing:  "#FDE68A",
          high:        "#F97316",  // orange-500
          highDark:    "#EA580C",
          highBg:      "#FFF7ED",
          highRing:    "#FED7AA",
          critical:    "#EF4444",  // red-500
          criticalDark:"#DC2626",
          criticalBg:  "#FEF2F2",
          criticalRing:"#FECACA",
        },
        // Content area surfaces (light mode)
        surface: {
          50:  "#F8FAFC",
          100: "#F1F5F9",
          200: "#E2E8F0",
          300: "#CBD5E1",
          400: "#94A3B8",
          500: "#64748B",
          600: "#475569",
          700: "#334155",
          800: "#1E293B",
          900: "#0F172A",
          950: "#020617",
        },
        // Amber for warnings
        amber: {
          50:  "#FFFBEB",
          100: "#FEF3C7",
          200: "#FDE68A",
          300: "#FCD34D",
          400: "#FBBF24",
          500: "#F59E0B",
          600: "#D97706",
          700: "#B45309",
          800: "#92400E",
          900: "#78350F",
        },
      },
      boxShadow: {
        "card":      "0 1px 3px 0 rgb(0 0 0 / .07), 0 1px 2px -1px rgb(0 0 0 / .05)",
        "card-md":   "0 4px 12px -2px rgb(0 0 0 / .08), 0 2px 4px -2px rgb(0 0 0 / .05)",
        "card-lg":   "0 10px 30px -5px rgb(0 0 0 / .10), 0 4px 6px -4px rgb(0 0 0 / .05)",
        "sidebar":   "-4px 0 24px rgb(0 0 0 / .25)",
        "inner-sm":  "inset 0 1px 3px rgb(0 0 0 / .08)",
      },
      backgroundImage: {
        "grid-navy": "linear-gradient(rgba(99,102,241,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(99,102,241,.04) 1px,transparent 1px)",
        "gradient-brand": "linear-gradient(135deg, #312E81 0%, #1E1B4B 100%)",
        "gradient-card":  "linear-gradient(145deg, rgba(255,255,255,.9) 0%, rgba(248,250,252,1) 100%)",
      },
      backgroundSize: {
        "grid": "40px 40px",
      },
      keyframes: {
        "slide-in-right": {
          "0%":   { transform: "translateX(100%)", opacity: "0" },
          "100%": { transform: "translateX(0)",    opacity: "1" },
        },
      },
      animation: {
        "slide-right": "slide-in-right .3s ease-out",
      },
    },
  },
  plugins: [],
};
