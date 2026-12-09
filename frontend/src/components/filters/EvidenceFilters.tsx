import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Filter, X, Users, MapPin, Banknote, FileText,
  AlertTriangle, CheckCircle, ChevronDown, ChevronUp,
  Calendar, TrendingUp, Sliders
} from "lucide-react";

export interface EvidenceFilterState {
  relationshipTypes: {
    shared_director: boolean;
    shared_address: boolean;
    shared_bank: boolean;
    co_bid_history: boolean;
  };
  minConfidence: number;
  dateRange: {
    start: string;
    end: string;
  };
  onlyCollusive: boolean;
  minObservations: number;
}

interface EvidenceFiltersProps {
  filters: EvidenceFilterState;
  onFiltersChange: (filters: EvidenceFilterState) => void;
  stats?: {
    totalRelationships: number;
    filteredRelationships: number;
    byType: Record<string, number>;
  };
}

const RELATIONSHIP_TYPES = [
  {
    key: "shared_director" as const,
    label: "Shared Directors",
    icon: Users,
    color: "text-orange-600 dark:text-orange-400",
    bgColor: "bg-orange-500/10",
    description: "Common board members or executives",
  },
  {
    key: "shared_address" as const,
    label: "Shared Address",
    icon: MapPin,
    color: "text-amber-600 dark:text-amber-400",
    bgColor: "bg-amber-500/10",
    description: "Same registered or operational address",
  },
  {
    key: "shared_bank" as const,
    label: "Shared Bank Account",
    icon: Banknote,
    color: "text-rose-600 dark:text-rose-400",
    bgColor: "bg-rose-500/10",
    description: "Common financial accounts",
  },
  {
    key: "co_bid_history" as const,
    label: "Co-Bidding History",
    icon: FileText,
    color: "text-indigo-600 dark:text-indigo-400",
    bgColor: "bg-indigo-500/10",
    description: "Joint bids or coordinated submissions",
  },
];

export default function EvidenceFilters({
  filters,
  onFiltersChange,
  stats,
}: EvidenceFiltersProps) {
  const [isExpanded, setIsExpanded] = useState(true);

  const handleRelationshipTypeToggle = (key: keyof typeof filters.relationshipTypes) => {
    onFiltersChange({
      ...filters,
      relationshipTypes: {
        ...filters.relationshipTypes,
        [key]: !filters.relationshipTypes[key],
      },
    });
  };

  const handleConfidenceChange = (value: number) => {
    onFiltersChange({
      ...filters,
      minConfidence: value,
    });
  };

  const handleDateRangeChange = (field: "start" | "end", value: string) => {
    onFiltersChange({
      ...filters,
      dateRange: {
        ...filters.dateRange,
        [field]: value,
      },
    });
  };

  const handleCollusiveToggle = () => {
    onFiltersChange({
      ...filters,
      onlyCollusive: !filters.onlyCollusive,
    });
  };

  const handleMinObservationsChange = (value: number) => {
    onFiltersChange({
      ...filters,
      minObservations: value,
    });
  };

  const handleResetFilters = () => {
    onFiltersChange({
      relationshipTypes: {
        shared_director: true,
        shared_address: true,
        shared_bank: true,
        co_bid_history: true,
      },
      minConfidence: 0,
      dateRange: { start: "", end: "" },
      onlyCollusive: false,
      minObservations: 1,
    });
  };

  const activeFiltersCount =
    Object.values(filters.relationshipTypes).filter((v) => !v).length +
    (filters.minConfidence > 0 ? 1 : 0) +
    (filters.dateRange.start || filters.dateRange.end ? 1 : 0) +
    (filters.onlyCollusive ? 1 : 0) +
    (filters.minObservations > 1 ? 1 : 0);

  const hasActiveFilters = activeFiltersCount > 0;

  return (
    <div className="card-elevated backdrop-blur-md">
      {/* Header */}
      <div className="p-4 border-b border-surface-200 dark:border-navy-700">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-indigo-500/10 flex items-center justify-center">
              <Filter size={16} className="text-indigo-500" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Evidence Filters
              </h3>
              {hasActiveFilters && (
                <p className="text-xs text-indigo-600 dark:text-indigo-400 font-semibold">
                  {activeFiltersCount} filter{activeFiltersCount !== 1 ? "s" : ""} active
                </p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {hasActiveFilters && (
              <motion.button
                whileTap={{ scale: 0.95 }}
                onClick={handleResetFilters}
                className="text-xs font-semibold text-rose-600 dark:text-rose-400 hover:underline flex items-center gap-1"
              >
                <X size={12} />
                Reset
              </motion.button>
            )}
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="p-1 rounded-lg text-surface-500 dark:text-navy-400 hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors"
            >
              {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
          </div>
        </div>

        {/* Stats Summary */}
        {stats && (
          <div className="mt-3 pt-3 border-t border-surface-200/50 dark:border-navy-700/50 flex items-center justify-between text-xs">
            <span className="text-surface-500 dark:text-navy-400">
              Showing {stats.filteredRelationships} of {stats.totalRelationships} relationships
            </span>
            {stats.filteredRelationships < stats.totalRelationships && (
              <span className="text-amber-600 dark:text-amber-400 font-semibold">
                {stats.totalRelationships - stats.filteredRelationships} hidden by filters
              </span>
            )}
          </div>
        )}
      </div>

      {/* Filter Content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="p-4 space-y-5">
              {/* Relationship Type Toggles */}
              <div>
                <label className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wide mb-3 block">
                  Relationship Evidence Types
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {RELATIONSHIP_TYPES.map((type) => {
                    const Icon = type.icon;
                    const isActive = filters.relationshipTypes[type.key];
                    const count = stats?.byType[type.key] || 0;

                    return (
                      <motion.button
                        key={type.key}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => handleRelationshipTypeToggle(type.key)}
                        className={`p-3 rounded-xl border-2 transition-all text-left ${
                          isActive
                            ? `${type.bgColor} border-current ${type.color}`
                            : "bg-surface-50 dark:bg-navy-800/40 border-surface-200 dark:border-navy-700 text-surface-400 dark:text-navy-500"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <div className="flex items-center gap-2">
                            <Icon size={16} />
                            <span className="text-xs font-bold">{type.label}</span>
                          </div>
                          {isActive ? (
                            <CheckCircle size={14} className="flex-shrink-0" />
                          ) : (
                            <div className="w-3.5 h-3.5 rounded-full border-2 border-current flex-shrink-0" />
                          )}
                        </div>
                        <p className="text-[10px] opacity-75 leading-tight">{type.description}</p>
                        {count > 0 && (
                          <div className="mt-2 text-[10px] font-mono font-bold">
                            {count} relationship{count !== 1 ? "s" : ""}
                          </div>
                        )}
                      </motion.button>
                    );
                  })}
                </div>
              </div>

              {/* Confidence Threshold Slider */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wide flex items-center gap-1.5">
                    <TrendingUp size={12} />
                    Confidence Threshold
                  </label>
                  <span className="text-xs font-mono font-bold text-indigo-600 dark:text-indigo-400">
                    ≥ {(filters.minConfidence * 100).toFixed(0)}%
                  </span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="100"
                  step="5"
                  value={filters.minConfidence * 100}
                  onChange={(e) => handleConfidenceChange(Number(e.target.value) / 100)}
                  className="w-full h-2 rounded-full appearance-none cursor-pointer"
                  style={{
                    background: `linear-gradient(to right, #6366f1 0%, #6366f1 ${
                      filters.minConfidence * 100
                    }%, #e5e7eb ${filters.minConfidence * 100}%, #e5e7eb 100%)`,
                  }}
                />
                <div className="flex justify-between text-[10px] text-surface-400 dark:text-navy-500 mt-1">
                  <span>All Evidence</span>
                  <span>High Confidence Only</span>
                </div>
              </div>

              {/* Date Range */}
              <div>
                <label className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wide mb-2 flex items-center gap-1.5">
                  <Calendar size={12} />
                  Observation Date Range
                </label>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-[10px] text-surface-500 dark:text-navy-400 mb-1 block">
                      From
                    </label>
                    <input
                      type="date"
                      value={filters.dateRange.start}
                      onChange={(e) => handleDateRangeChange("start", e.target.value)}
                      className="input text-xs py-1.5 w-full"
                    />
                  </div>
                  <div>
                    <label className="text-[10px] text-surface-500 dark:text-navy-400 mb-1 block">
                      To
                    </label>
                    <input
                      type="date"
                      value={filters.dateRange.end}
                      onChange={(e) => handleDateRangeChange("end", e.target.value)}
                      className="input text-xs py-1.5 w-full"
                    />
                  </div>
                </div>
              </div>

              {/* Collusive Flag Filter */}
              <div className="flex items-center justify-between p-3 rounded-xl bg-rose-500/5 border border-rose-500/20">
                <div className="flex items-center gap-2">
                  <AlertTriangle size={16} className="text-rose-600 dark:text-rose-400" />
                  <div>
                    <p className="text-xs font-bold text-surface-900 dark:text-white">
                      Flagged as Collusive Only
                    </p>
                    <p className="text-[10px] text-surface-500 dark:text-navy-400">
                      Show only algorithmically flagged relationships
                    </p>
                  </div>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.onlyCollusive}
                    onChange={handleCollusiveToggle}
                    className="sr-only peer"
                  />
                  <div className="w-11 h-6 bg-surface-200 dark:bg-navy-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-rose-600"></div>
                </label>
              </div>

              {/* Minimum Observations */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wide flex items-center gap-1.5">
                    <Sliders size={12} />
                    Minimum Observations
                  </label>
                  <span className="text-xs font-mono font-bold text-indigo-600 dark:text-indigo-400">
                    ≥ {filters.minObservations}
                  </span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="10"
                  step="1"
                  value={filters.minObservations}
                  onChange={(e) => handleMinObservationsChange(Number(e.target.value))}
                  className="w-full h-2 rounded-full appearance-none cursor-pointer"
                  style={{
                    background: `linear-gradient(to right, #8b5cf6 0%, #8b5cf6 ${
                      ((filters.minObservations - 1) / 9) * 100
                    }%, #e5e7eb ${((filters.minObservations - 1) / 9) * 100}%, #e5e7eb 100%)`,
                  }}
                />
                <div className="flex justify-between text-[10px] text-surface-400 dark:text-navy-500 mt-1">
                  <span>Single observation</span>
                  <span>Repeated patterns</span>
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
