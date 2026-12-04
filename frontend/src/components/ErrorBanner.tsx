import { motion } from "framer-motion";
import clsx from "clsx";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { shakeVariant } from "@/lib/motion";

interface Props {
  message: string;
  onRetry?: () => void;
  className?: string;
}

export default function ErrorBanner({ message, onRetry, className }: Props) {
  return (
    <motion.div
      variants={shakeVariant}
      initial="hidden"
      animate="visible"
      className={clsx(
        "flex items-start gap-3 rounded-xl border border-red-200 bg-red-50",
        "dark:bg-red-900/20 dark:border-red-800/60",
        "px-4 py-3",
        className,
      )}
    >
      <motion.div
        animate={{ rotate: [0, -10, 10, -10, 0] }}
        transition={{ delay: 0.1, duration: 0.5 }}
      >
        <AlertTriangle size={16} className="text-red-500 flex-shrink-0 mt-0.5" />
      </motion.div>
      <p className="flex-1 text-sm text-red-700 dark:text-red-300 font-medium min-w-0 break-words">
        {message}
      </p>
      {onRetry && (
        <motion.button
          onClick={onRetry}
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          className="flex items-center gap-1.5 text-xs text-red-600 dark:text-red-400
                     hover:text-red-800 dark:hover:text-red-200 flex-shrink-0
                     font-semibold transition-colors"
        >
          <RefreshCw size={12} />
          Retry
        </motion.button>
      )}
    </motion.div>
  );
}
