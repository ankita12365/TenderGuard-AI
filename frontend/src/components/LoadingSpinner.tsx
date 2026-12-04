import { motion } from "framer-motion";
import clsx from "clsx";

interface Props {
  message?: string;
  size?: "sm" | "md" | "lg";
  className?: string;
  inline?: boolean;
}

const SIZES = { sm: 24, md: 40, lg: 60 };

export default function LoadingSpinner({ message, size = "md", className, inline }: Props) {
  const s = SIZES[size];

  if (inline) {
    return (
      <span
        className={clsx(
          "inline-block animate-spin rounded-full border-2",
          "border-surface-200 border-t-indigo-500",
          size === "sm" ? "h-4 w-4" : size === "lg" ? "h-12 w-12" : "h-8 w-8",
          className,
        )}
        role="status" aria-label="Loading"
      />
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25 }}
      className={clsx("flex flex-col items-center justify-center gap-4 py-16", className)}
    >
      {/* Dual-ring orbit spinner */}
      <div className="relative" style={{ width: s, height: s }}>
        {/* Outer orbit ring */}
        <motion.div
          className="absolute inset-0 rounded-full border-2 border-transparent"
          style={{ borderTopColor: "#6366f1", borderRightColor: "#8b5cf633" }}
          animate={{ rotate: 360 }}
          transition={{ repeat: Infinity, duration: 1.1, ease: "linear" }}
        />
        {/* Inner counter-orbit */}
        <motion.div
          className="absolute rounded-full border-2 border-transparent"
          style={{
            inset: s * 0.2,
            borderTopColor: "#c084fc",
            borderLeftColor: "#f472b633",
          }}
          animate={{ rotate: -360 }}
          transition={{ repeat: Infinity, duration: 0.85, ease: "linear" }}
        />
        {/* Center pulsing dot */}
        <motion.div
          className="absolute rounded-full bg-indigo-500"
          style={{ inset: s * 0.4 }}
          animate={{ scale: [1, 1.4, 1], opacity: [0.8, 0.3, 0.8] }}
          transition={{ repeat: Infinity, duration: 1.4, ease: "easeInOut" }}
        />
        {/* Ping ring */}
        <motion.div
          className="absolute inset-0 rounded-full border border-indigo-400/20"
          animate={{ scale: [1, 1.5, 1], opacity: [0.4, 0, 0.4] }}
          transition={{ repeat: Infinity, duration: 2, ease: "easeInOut" }}
        />
      </div>

      {message && (
        <motion.p
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="text-sm text-surface-500 dark:text-navy-400 font-medium tracking-wide"
        >
          {message}
        </motion.p>
      )}
    </motion.div>
  );
}
