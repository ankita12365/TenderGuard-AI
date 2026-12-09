import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Play, Pause, SkipBack, SkipForward, FastForward,
  Calendar, Clock, Zap, TrendingUp
} from "lucide-react";

interface TemporalPlaybackControlsProps {
  dates: string[]; // Sorted array of dates (YYYY-MM-DD format)
  currentIndex: number;
  onIndexChange: (index: number) => void;
  isPlaying: boolean;
  onPlayPauseToggle: () => void;
  playbackSpeed?: number;
  onSpeedChange?: (speed: number) => void;
  stats?: {
    totalEvents: number;
    visibleEvents: number;
    newConnectionsAtDate?: number;
  };
}

const SPEED_OPTIONS = [
  { value: 500, label: "2x", icon: "⚡" },
  { value: 900, label: "1x", icon: "▶" },
  { value: 1500, label: "0.5x", icon: "🐌" },
];

export default function TemporalPlaybackControls({
  dates,
  currentIndex,
  onIndexChange,
  isPlaying,
  onPlayPauseToggle,
  playbackSpeed = 900,
  onSpeedChange,
  stats,
}: TemporalPlaybackControlsProps) {
  const [isDragging, setIsDragging] = useState(false);

  const currentDate = currentIndex >= 0 && currentIndex < dates.length ? dates[currentIndex] : null;
  const progress = dates.length > 0 ? ((currentIndex + 1) / dates.length) * 100 : 0;

  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newIndex = parseInt(e.target.value);
    onIndexChange(newIndex);
  };

  const handlePrevious = () => {
    if (currentIndex > 0) {
      onIndexChange(currentIndex - 1);
    }
  };

  const handleNext = () => {
    if (currentIndex < dates.length - 1) {
      onIndexChange(currentIndex + 1);
    }
  };

  const handleSkipToStart = () => {
    onIndexChange(0);
  };

  const handleSkipToEnd = () => {
    onIndexChange(dates.length - 1);
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString("en-GB", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  if (dates.length === 0) {
    return (
      <div className="card-elevated p-4 text-center">
        <Clock size={24} className="mx-auto text-surface-300 dark:text-navy-700 mb-2" />
        <p className="text-xs text-surface-500 dark:text-navy-400">
          No temporal data available for playback
        </p>
      </div>
    );
  }

  return (
    <div className="card-elevated p-5 space-y-4 backdrop-blur-md">
      {/* Header */}
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Clock size={16} className="text-indigo-500" />
            <h3 className="text-sm font-bold text-surface-900 dark:text-white">
              Temporal Network Playback
            </h3>
          </div>
          <p className="text-xs text-surface-500 dark:text-navy-400">
            Visualize relationship formation over time ({dates.length} time points)
          </p>
        </div>

        {/* Speed Controls */}
        {onSpeedChange && (
          <div className="flex items-center gap-1.5 bg-surface-100 dark:bg-navy-800 rounded-xl p-1 border border-surface-200 dark:border-navy-700">
            {SPEED_OPTIONS.map((option) => (
              <button
                key={option.value}
                onClick={() => onSpeedChange(option.value)}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                  playbackSpeed === option.value
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                }`}
                title={`${option.label} speed`}
              >
                {option.icon} {option.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Current Date Display */}
      <AnimatePresence mode="wait">
        {currentDate && (
          <motion.div
            key={currentDate}
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.2 }}
            className="text-center py-3 px-4 rounded-xl bg-gradient-to-r from-indigo-500/10 to-purple-500/10 border border-indigo-500/20"
          >
            <div className="flex items-center justify-center gap-2 mb-1">
              <Calendar size={14} className="text-indigo-500" />
              <p className="text-xs font-semibold text-surface-500 dark:text-navy-400 uppercase tracking-wide">
                Current Time Point
              </p>
            </div>
            <p className="text-xl font-black font-mono text-indigo-600 dark:text-indigo-400">
              {formatDate(currentDate)}
            </p>
            <p className="text-xs text-surface-500 dark:text-navy-400 mt-1">
              Checkpoint {currentIndex + 1} of {dates.length}
            </p>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Timeline Slider */}
      <div className="space-y-2">
        <div className="relative">
          {/* Progress bar background */}
          <div className="h-2 rounded-full bg-surface-200 dark:bg-navy-800 overflow-hidden">
            <motion.div
              className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 shadow-glow-indigo"
              initial={{ width: 0 }}
              animate={{ width: `${progress}%` }}
              transition={{ duration: 0.3 }}
            />
          </div>

          {/* Slider input */}
          <input
            type="range"
            min="0"
            max={dates.length - 1}
            value={currentIndex}
            onChange={handleSliderChange}
            onMouseDown={() => setIsDragging(true)}
            onMouseUp={() => setIsDragging(false)}
            onTouchStart={() => setIsDragging(true)}
            onTouchEnd={() => setIsDragging(false)}
            className="absolute top-0 left-0 w-full h-2 opacity-0 cursor-pointer"
            style={{ marginTop: 0 }}
          />
        </div>

        {/* Timeline labels */}
        <div className="flex justify-between text-[10px] text-surface-400 dark:text-navy-500 font-mono">
          <span>{dates.length > 0 ? formatDate(dates[0]) : "—"}</span>
          <span>{dates.length > 0 ? formatDate(dates[dates.length - 1]) : "—"}</span>
        </div>
      </div>

      {/* Playback Controls */}
      <div className="flex items-center justify-center gap-2">
        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={handleSkipToStart}
          disabled={currentIndex === 0}
          className="p-2 rounded-lg text-surface-600 dark:text-navy-300 hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
          title="Skip to start"
        >
          <SkipBack size={18} />
        </motion.button>

        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={handlePrevious}
          disabled={currentIndex === 0}
          className="p-2 rounded-lg text-surface-600 dark:text-navy-300 hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
          title="Previous"
        >
          <SkipBack size={18} className="rotate-180" />
        </motion.button>

        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={onPlayPauseToggle}
          className={`p-3 rounded-xl font-semibold transition-all shadow-lg ${
            isPlaying
              ? "bg-amber-500 hover:bg-amber-600 text-white shadow-glow-amber"
              : "bg-indigo-600 hover:bg-indigo-500 text-white shadow-glow-indigo"
          }`}
          title={isPlaying ? "Pause" : "Play"}
        >
          {isPlaying ? <Pause size={20} /> : <Play size={20} className="ml-0.5" />}
        </motion.button>

        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={handleNext}
          disabled={currentIndex === dates.length - 1}
          className="p-2 rounded-lg text-surface-600 dark:text-navy-300 hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
          title="Next"
        >
          <SkipForward size={18} />
        </motion.button>

        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={handleSkipToEnd}
          disabled={currentIndex === dates.length - 1}
          className="p-2 rounded-lg text-surface-600 dark:text-navy-300 hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
          title="Skip to end"
        >
          <SkipForward size={18} className="rotate-180" />
        </motion.button>
      </div>

      {/* Stats Display */}
      {stats && (
        <div className="grid grid-cols-3 gap-3 pt-3 border-t border-surface-200 dark:border-navy-700">
          <div className="text-center">
            <p className="text-xs text-surface-500 dark:text-navy-400 mb-1">Total Events</p>
            <p className="text-lg font-black font-mono text-surface-900 dark:text-white">
              {stats.totalEvents}
            </p>
          </div>
          <div className="text-center">
            <p className="text-xs text-surface-500 dark:text-navy-400 mb-1">Currently Visible</p>
            <p className="text-lg font-black font-mono text-indigo-600 dark:text-indigo-400">
              {stats.visibleEvents}
            </p>
          </div>
          {stats.newConnectionsAtDate !== undefined && (
            <div className="text-center">
              <p className="text-xs text-surface-500 dark:text-navy-400 mb-1 flex items-center justify-center gap-1">
                <TrendingUp size={11} />
                New at Date
              </p>
              <p className="text-lg font-black font-mono text-emerald-600 dark:text-emerald-400">
                {stats.newConnectionsAtDate}
              </p>
            </div>
          )}
        </div>
      )}

      {/* Playback Indicator */}
      {isPlaying && (
        <motion.div
          initial={{ opacity: 0, y: 5 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex items-center justify-center gap-2 text-xs text-amber-600 dark:text-amber-400 font-semibold"
        >
          <Zap size={14} className="animate-pulse" />
          <span>Playing network evolution...</span>
        </motion.div>
      )}
    </div>
  );
}
