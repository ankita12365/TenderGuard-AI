import { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Database, Calendar, FileText, Users, Package, TrendingUp,
  CheckCircle, AlertTriangle, XCircle, Download, Trash2,
  RefreshCw, Eye, FileSpreadsheet, Clock, BarChart3, Settings
} from "lucide-react";

export interface Dataset {
  id: number;
  name: string;
  type: "tender" | "vendor" | "bid" | "contract" | "mixed";
  upload_date: string;
  uploaded_by: string;
  status: "processed" | "processing" | "failed" | "archived";
  version: number;
  file_name: string;
  file_size: number;
  record_count: {
    total: number;
    tenders?: number;
    vendors?: number;
    bids?: number;
    contracts?: number;
  };
  processing_stats?: {
    duration_seconds: number;
    errors: number;
    warnings: number;
    duplicates_found: number;
  };
  metadata?: {
    source?: string;
    date_range?: { start: string; end: string };
    departments?: string[];
    tender_value_range?: { min: number; max: number; currency: string };
  };
  previous_version_id?: number;
  notes?: string;
}

interface DatasetManagementProps {
  datasets: Dataset[];
  onDelete?: (datasetId: number) => void;
  onReprocess?: (datasetId: number) => void;
  onDownload?: (datasetId: number) => void;
  onView?: (datasetId: number) => void;
  onArchive?: (datasetId: number) => void;
}

const DATASET_TYPE_CONFIG = {
  tender: { label: "Tenders", icon: FileText, color: "text-indigo-600 dark:text-indigo-400 bg-indigo-500/10" },
  vendor: { label: "Vendors", icon: Users, color: "text-purple-600 dark:text-purple-400 bg-purple-500/10" },
  bid: { label: "Bids", icon: Package, color: "text-amber-600 dark:text-amber-400 bg-amber-500/10" },
  contract: { label: "Contracts", icon: FileSpreadsheet, color: "text-emerald-600 dark:text-emerald-400 bg-emerald-500/10" },
  mixed: { label: "Mixed", icon: Database, color: "text-blue-600 dark:text-blue-400 bg-blue-500/10" },
};

const STATUS_CONFIG = {
  processed: { label: "Processed", icon: CheckCircle, color: "text-emerald-600 dark:text-emerald-400 bg-emerald-500/10" },
  processing: { label: "Processing", icon: RefreshCw, color: "text-blue-600 dark:text-blue-400 bg-blue-500/10" },
  failed: { label: "Failed", icon: XCircle, color: "text-rose-600 dark:text-rose-400 bg-rose-500/10" },
  archived: { label: "Archived", icon: Package, color: "text-surface-500 dark:text-navy-500 bg-surface-200 dark:bg-navy-700" },
};

export default function DatasetManagement({
  datasets,
  onDelete,
  onReprocess,
  onDownload,
  onView,
  onArchive,
}: DatasetManagementProps) {
  const [selectedType, setSelectedType] = useState<Dataset["type"] | "all">("all");
  const [selectedStatus, setSelectedStatus] = useState<Dataset["status"] | "all">("all");
  const [sortBy, setSortBy] = useState<"date" | "name" | "size" | "records">("date");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [expandedId, setExpandedId] = useState<number | null>(null);

  // Filter and sort datasets
  const filteredDatasets = useMemo(() => {
    let filtered = datasets;

    if (selectedType !== "all") {
      filtered = filtered.filter((d) => d.type === selectedType);
    }

    if (selectedStatus !== "all") {
      filtered = filtered.filter((d) => d.status === selectedStatus);
    }

    // Sort
    filtered.sort((a, b) => {
      let comparison = 0;
      switch (sortBy) {
        case "date":
          comparison = new Date(a.upload_date).getTime() - new Date(b.upload_date).getTime();
          break;
        case "name":
          comparison = a.name.localeCompare(b.name);
          break;
        case "size":
          comparison = a.file_size - b.file_size;
          break;
        case "records":
          comparison = a.record_count.total - b.record_count.total;
          break;
      }
      return sortOrder === "asc" ? comparison : -comparison;
    });

    return filtered;
  }, [datasets, selectedType, selectedStatus, sortBy, sortOrder]);

  // Summary statistics
  const stats = useMemo(() => {
    const total = datasets.length;
    const totalRecords = datasets.reduce((sum, d) => sum + d.record_count.total, 0);
    const totalSize = datasets.reduce((sum, d) => sum + d.file_size, 0);
    const processed = datasets.filter((d) => d.status === "processed").length;
    const failed = datasets.filter((d) => d.status === "failed").length;

    return { total, totalRecords, totalSize, processed, failed };
  }, [datasets]);

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDuration = (seconds: number): string => {
    if (seconds < 60) return `${seconds}s`;
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${minutes}m ${secs}s`;
  };

  if (datasets.length === 0) {
    return (
      <div className="card-elevated text-center py-12">
        <Database size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          No datasets uploaded yet.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          Upload your first dataset to begin analysis.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Summary Stats */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div className="card-elevated p-4">
          <div className="flex items-center gap-2 mb-2">
            <Database size={16} className="text-indigo-500" />
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Total Datasets
            </p>
          </div>
          <p className="text-2xl font-black font-mono text-surface-900 dark:text-white">
            {stats.total}
          </p>
        </div>

        <div className="card-elevated p-4">
          <div className="flex items-center gap-2 mb-2">
            <BarChart3 size={16} className="text-purple-500" />
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Total Records
            </p>
          </div>
          <p className="text-2xl font-black font-mono text-surface-900 dark:text-white">
            {stats.totalRecords.toLocaleString()}
          </p>
        </div>

        <div className="card-elevated p-4">
          <div className="flex items-center gap-2 mb-2">
            <Package size={16} className="text-amber-500" />
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Total Size
            </p>
          </div>
          <p className="text-2xl font-black font-mono text-surface-900 dark:text-white">
            {formatFileSize(stats.totalSize)}
          </p>
        </div>

        <div className="card-elevated p-4">
          <div className="flex items-center gap-2 mb-2">
            <CheckCircle size={16} className="text-emerald-500" />
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Processed
            </p>
          </div>
          <p className="text-2xl font-black font-mono text-emerald-600 dark:text-emerald-400">
            {stats.processed}
          </p>
        </div>

        <div className="card-elevated p-4">
          <div className="flex items-center gap-2 mb-2">
            <XCircle size={16} className="text-rose-500" />
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Failed
            </p>
          </div>
          <p className="text-2xl font-black font-mono text-rose-600 dark:text-rose-400">
            {stats.failed}
          </p>
        </div>
      </div>

      {/* Filters and Controls */}
      <div className="card-elevated p-4 backdrop-blur-md">
        <div className="flex flex-wrap items-center gap-3">
          {/* Type Filter */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">
              Type:
            </span>
            <div className="flex items-center gap-1 bg-surface-100 dark:bg-navy-800 p-1 rounded-xl">
              <button
                onClick={() => setSelectedType("all")}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                  selectedType === "all"
                    ? "bg-indigo-600 text-white"
                    : "text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                }`}
              >
                All
              </button>
              {Object.entries(DATASET_TYPE_CONFIG).map(([type, config]) => {
                const Icon = config.icon;
                return (
                  <button
                    key={type}
                    onClick={() => setSelectedType(type as Dataset["type"])}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all flex items-center gap-1 ${
                      selectedType === type
                        ? "bg-indigo-600 text-white"
                        : "text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                    }`}
                  >
                    <Icon size={12} />
                    {config.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Status Filter */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">
              Status:
            </span>
            <div className="flex items-center gap-1 bg-surface-100 dark:bg-navy-800 p-1 rounded-xl">
              <button
                onClick={() => setSelectedStatus("all")}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                  selectedStatus === "all"
                    ? "bg-indigo-600 text-white"
                    : "text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                }`}
              >
                All
              </button>
              {Object.entries(STATUS_CONFIG).map(([status, config]) => (
                <button
                  key={status}
                  onClick={() => setSelectedStatus(status as Dataset["status"])}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                    selectedStatus === status
                      ? "bg-indigo-600 text-white"
                      : "text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                  }`}
                >
                  {config.label}
                </button>
              ))}
            </div>
          </div>

          {/* Sort Controls */}
          <div className="flex items-center gap-2 ml-auto">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">
              Sort:
            </span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as any)}
              className="px-3 py-1.5 rounded-xl text-xs bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold"
            >
              <option value="date">Upload Date</option>
              <option value="name">Name</option>
              <option value="size">File Size</option>
              <option value="records">Record Count</option>
            </select>
            <button
              onClick={() => setSortOrder(sortOrder === "asc" ? "desc" : "asc")}
              className="p-1.5 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-600 dark:text-navy-300 hover:text-indigo-500 transition-colors"
              title={sortOrder === "asc" ? "Ascending" : "Descending"}
            >
              <TrendingUp size={16} className={sortOrder === "desc" ? "rotate-180" : ""} />
            </button>
          </div>
        </div>

        <div className="mt-3 pt-3 border-t border-surface-200 dark:border-navy-700">
          <p className="text-xs text-surface-500 dark:text-navy-400">
            Showing <strong className="text-surface-900 dark:text-white">{filteredDatasets.length}</strong> of{" "}
            <strong className="text-surface-900 dark:text-white">{datasets.length}</strong> datasets
          </p>
        </div>
      </div>

      {/* Dataset List */}
      <div className="space-y-3">
        <AnimatePresence>
          {filteredDatasets.map((dataset, index) => {
            const typeConfig = DATASET_TYPE_CONFIG[dataset.type];
            const statusConfig = STATUS_CONFIG[dataset.status];
            const TypeIcon = typeConfig.icon;
            const StatusIcon = statusConfig.icon;
            const isExpanded = expandedId === dataset.id;

            return (
              <motion.div
                key={dataset.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                transition={{ delay: index * 0.03 }}
                className="card-elevated overflow-hidden backdrop-blur-md"
              >
                {/* Main Info */}
                <div className="p-4">
                  <div className="flex items-start gap-3">
                    {/* Icon */}
                    <div className={`p-2.5 rounded-xl ${typeConfig.color}`}>
                      <TypeIcon size={20} />
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-start justify-between gap-3 mb-2">
                        <div>
                          <h4 className="text-sm font-bold text-surface-900 dark:text-white leading-tight mb-1">
                            {dataset.name}
                          </h4>
                          <div className="flex flex-wrap items-center gap-2 text-xs text-surface-500 dark:text-navy-400">
                            <span className="font-mono">{dataset.file_name}</span>
                            <span className="text-surface-300 dark:text-navy-700">•</span>
                            <span className="font-mono font-semibold">{formatFileSize(dataset.file_size)}</span>
                            <span className="text-surface-300 dark:text-navy-700">•</span>
                            <span>v{dataset.version}</span>
                          </div>
                        </div>

                        {/* Status Badge */}
                        <div className={`px-2.5 py-1 rounded-lg flex items-center gap-1.5 ${statusConfig.color}`}>
                          <StatusIcon size={12} className={statusConfig.icon === RefreshCw ? "animate-spin" : ""} />
                          <span className="text-xs font-bold uppercase">{statusConfig.label}</span>
                        </div>
                      </div>

                      {/* Metadata Row */}
                      <div className="flex flex-wrap items-center gap-3 mb-3 text-[11px] text-surface-600 dark:text-navy-300">
                        <div className="flex items-center gap-1">
                          <Calendar size={10} />
                          <span>
                            {new Date(dataset.upload_date).toLocaleDateString("en-GB", {
                              day: "2-digit",
                              month: "short",
                              year: "numeric",
                            })}
                          </span>
                        </div>
                        <span className="text-surface-300 dark:text-navy-700">•</span>
                        <span>by {dataset.uploaded_by}</span>
                        <span className="text-surface-300 dark:text-navy-700">•</span>
                        <div className="font-mono font-semibold">
                          {dataset.record_count.total.toLocaleString()} records
                        </div>
                      </div>

                      {/* Record Breakdown */}
                      <div className="flex flex-wrap items-center gap-2 mb-3">
                        {dataset.record_count.tenders !== undefined && dataset.record_count.tenders > 0 && (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
                            {dataset.record_count.tenders} tenders
                          </span>
                        )}
                        {dataset.record_count.vendors !== undefined && dataset.record_count.vendors > 0 && (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-purple-500/15 text-purple-600 dark:text-purple-400">
                            {dataset.record_count.vendors} vendors
                          </span>
                        )}
                        {dataset.record_count.bids !== undefined && dataset.record_count.bids > 0 && (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-600 dark:text-amber-400">
                            {dataset.record_count.bids} bids
                          </span>
                        )}
                        {dataset.record_count.contracts !== undefined && dataset.record_count.contracts > 0 && (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                            {dataset.record_count.contracts} contracts
                          </span>
                        )}
                      </div>

                      {/* Actions */}
                      <div className="flex flex-wrap items-center gap-2">
                        {onView && (
                          <motion.button
                            whileTap={{ scale: 0.95 }}
                            onClick={() => onView(dataset.id)}
                            className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
                          >
                            <Eye size={12} />
                            View Records
                          </motion.button>
                        )}

                        {onDownload && dataset.status === "processed" && (
                          <motion.button
                            whileTap={{ scale: 0.95 }}
                            onClick={() => onDownload(dataset.id)}
                            className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
                          >
                            <Download size={12} />
                            Export
                          </motion.button>
                        )}

                        {onReprocess && (dataset.status === "failed" || dataset.status === "processed") && (
                          <motion.button
                            whileTap={{ scale: 0.95 }}
                            onClick={() => onReprocess(dataset.id)}
                            className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
                          >
                            <RefreshCw size={12} />
                            Reprocess
                          </motion.button>
                        )}

                        <button
                          onClick={() => setExpandedId(isExpanded ? null : dataset.id)}
                          className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
                        >
                          <Settings size={12} />
                          {isExpanded ? "Hide" : "Details"}
                        </button>

                        {onDelete && dataset.status !== "processing" && (
                          <motion.button
                            whileTap={{ scale: 0.95 }}
                            onClick={() => {
                              if (confirm(`Delete dataset "${dataset.name}"? This action cannot be undone.`)) {
                                onDelete(dataset.id);
                              }
                            }}
                            className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 ml-auto"
                          >
                            <Trash2 size={12} />
                            Delete
                          </motion.button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Expanded Details */}
                <AnimatePresence>
                  {isExpanded && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.2 }}
                      className="border-t border-surface-200 dark:border-navy-700 bg-surface-50/50 dark:bg-navy-800/50"
                    >
                      <div className="p-4 space-y-4">
                        {/* Processing Stats */}
                        {dataset.processing_stats && (
                          <div>
                            <h5 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase mb-2">
                              Processing Statistics
                            </h5>
                            <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                              <div className="p-2 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700">
                                <p className="text-[10px] text-surface-500 dark:text-navy-400 uppercase mb-0.5">
                                  Duration
                                </p>
                                <p className="text-sm font-bold font-mono text-surface-900 dark:text-white">
                                  {formatDuration(dataset.processing_stats.duration_seconds)}
                                </p>
                              </div>
                              <div className="p-2 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700">
                                <p className="text-[10px] text-surface-500 dark:text-navy-400 uppercase mb-0.5">
                                  Errors
                                </p>
                                <p className="text-sm font-bold font-mono text-rose-600 dark:text-rose-400">
                                  {dataset.processing_stats.errors}
                                </p>
                              </div>
                              <div className="p-2 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700">
                                <p className="text-[10px] text-surface-500 dark:text-navy-400 uppercase mb-0.5">
                                  Warnings
                                </p>
                                <p className="text-sm font-bold font-mono text-amber-600 dark:text-amber-400">
                                  {dataset.processing_stats.warnings}
                                </p>
                              </div>
                              <div className="p-2 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700">
                                <p className="text-[10px] text-surface-500 dark:text-navy-400 uppercase mb-0.5">
                                  Duplicates
                                </p>
                                <p className="text-sm font-bold font-mono text-purple-600 dark:text-purple-400">
                                  {dataset.processing_stats.duplicates_found}
                                </p>
                              </div>
                            </div>
                          </div>
                        )}

                        {/* Metadata */}
                        {dataset.metadata && (
                          <div>
                            <h5 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase mb-2">
                              Dataset Metadata
                            </h5>
                            <div className="p-3 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-xs space-y-2">
                              {dataset.metadata.source && (
                                <div className="flex items-center justify-between">
                                  <span className="text-surface-500 dark:text-navy-400">Source:</span>
                                  <span className="font-semibold text-surface-900 dark:text-white">
                                    {dataset.metadata.source}
                                  </span>
                                </div>
                              )}
                              {dataset.metadata.date_range && (
                                <div className="flex items-center justify-between">
                                  <span className="text-surface-500 dark:text-navy-400">Date Range:</span>
                                  <span className="font-mono text-surface-900 dark:text-white">
                                    {new Date(dataset.metadata.date_range.start).toLocaleDateString()} -{" "}
                                    {new Date(dataset.metadata.date_range.end).toLocaleDateString()}
                                  </span>
                                </div>
                              )}
                              {dataset.metadata.departments && dataset.metadata.departments.length > 0 && (
                                <div>
                                  <span className="text-surface-500 dark:text-navy-400 block mb-1">
                                    Departments ({dataset.metadata.departments.length}):
                                  </span>
                                  <div className="flex flex-wrap gap-1">
                                    {dataset.metadata.departments.slice(0, 5).map((dept, idx) => (
                                      <span
                                        key={idx}
                                        className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/15 text-indigo-600 dark:text-indigo-400"
                                      >
                                        {dept}
                                      </span>
                                    ))}
                                    {dataset.metadata.departments!.length > 5 && (
                                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-surface-200 dark:bg-navy-700 text-surface-600 dark:text-navy-300">
                                        +{dataset.metadata.departments!.length - 5} more
                                      </span>
                                    )}
                                  </div>
                                </div>
                              )}
                            </div>
                          </div>
                        )}

                        {/* Notes */}
                        {dataset.notes && (
                          <div>
                            <h5 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase mb-2">
                              Notes
                            </h5>
                            <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed p-3 rounded-lg bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700">
                              {dataset.notes}
                            </p>
                          </div>
                        )}

                        {/* Version Info */}
                        {dataset.previous_version_id && (
                          <div className="p-2 rounded-lg bg-blue-500/5 border border-blue-500/20 text-xs">
                            <p className="text-blue-600 dark:text-blue-400">
                              <strong>Version {dataset.version}</strong> - Reprocessed from dataset #
                              {dataset.previous_version_id}
                            </p>
                          </div>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>

      {filteredDatasets.length === 0 && (
        <div className="card-elevated text-center py-12">
          <AlertTriangle size={40} className="mx-auto text-amber-500 mb-3" />
          <p className="text-sm text-surface-600 dark:text-navy-400">
            No datasets match the selected filters.
          </p>
          <button
            onClick={() => {
              setSelectedType("all");
              setSelectedStatus("all");
            }}
            className="mt-3 btn-secondary text-xs px-4 py-2"
          >
            Clear Filters
          </button>
        </div>
      )}
    </div>
  );
}
