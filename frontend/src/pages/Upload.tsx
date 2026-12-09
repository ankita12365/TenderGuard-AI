import { useState, useRef, useEffect, type ChangeEvent, type DragEvent } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Upload as UploadIcon, CheckCircle, AlertTriangle, Play, X,
  FileText, Users, Gavel, TrendingUp, AlertCircle, Clock, ChevronDown,
  ChevronUp, Zap, ShieldCheck, ShieldAlert, BarChart2, RefreshCw,
  Search, Trash2, Download, Layers, Building,
  DollarSign, Activity, Calendar, FileSpreadsheet, ExternalLink,
  Eye, Check, ListFilter,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  uploadCSV,
  uploadExcel,
  previewUpload,
  previewPdf,
  confirmPdfIngest,
  downloadTemplate,
  fetchDemoFiles,
  downloadDemoFile,
  fetchQuarantineRecords,
  exportQuarantineCsv,
  resolveQuarantineRecord,
  rollbackIngestJob,
  batchScore,
  fetchAnalyticsSummary,
  fetchIngestHistory,
  fetchIngestStats,
  deleteIngestHistory,
  clearIngestHistory,
} from "@/services/api";
import type {
  IngestSheetType,
  IngestPreviewResponse,
  PdfPreviewResponse,
  QuarantineRecord,
  AnalyticsSummary,
  IngestHistoryItem,
  IngestStatsResponse,
  IngestedRecordItem,
} from "@/types";
import { useAuth } from "@/contexts/AuthContext";
import { Navigate, Link } from "react-router-dom";
import { fadeUp } from "@/lib/motion";

const STORAGE_KEY = "tg_persistent_ingest_history_v2";

const SHEET_LABELS: Record<string, string> = {
  tenders: "Tenders",
  vendors: "Vendors",
  bids: "Bids",
  vendor_relationships: "Relationships",
  historical_awards: "Historical Awards",
  boq_items: "BOQ Line Items",
  multi_sheet: "Multi-Sheet Excel",
  pdf: "Tender PDF / OCR",
};

const SHEET_ICONS: Record<string, React.ReactNode> = {
  tenders: <FileText size={15} />,
  vendors: <Users size={15} />,
  bids: <Gavel size={15} />,
  vendor_relationships: <Layers size={15} />,
  historical_awards: <TrendingUp size={15} />,
  boq_items: <FileSpreadsheet size={15} />,
  multi_sheet: <FileSpreadsheet size={15} />,
  pdf: <FileText size={15} />,
};

const REQUIRED_COLS: Record<string, { col: string; note?: string }[]> = {
  tenders: [
    { col: "title" }, { col: "department" }, { col: "estimated_value" },
    { col: "currency" }, { col: "published_date", note: "YYYY-MM-DD" },
    { col: "deadline", note: "YYYY-MM-DD" }, { col: "category" },
    { col: "description" }, { col: "status" },
  ],
  bids: [
    { col: "tender_id", note: "int or TND-XXXX ref" },
    { col: "vendor_id", note: "int or use vendor_name" },
    { col: "bid_amount" },
    { col: "submission_date", note: "YYYY-MM-DD" },
    { col: "is_winner", note: "true/false" },
    { col: "technical_score", note: "optional" },
    { col: "financial_score", note: "optional" },
  ],
  vendors: [
    { col: "name" }, { col: "registration_number" }, { col: "address" },
    { col: "incorporation_date", note: "YYYY-MM-DD" },
    { col: "directors", note: "comma-separated" },
    { col: "contact_email" },
  ],
  boq_items: [
    { col: "tender_id", note: "TND-9001 or DB ID" },
    { col: "vendor_id", note: "V001 / reg / ID" },
    { col: "item_code" },
    { col: "item_description" },
    { col: "quantity" },
    { col: "unit_price" },
    { col: "benchmark_price", note: "optional" },
    { col: "currency", note: "INR/USD" },
  ],
};

function riskBadge(score?: number | null) {
  if (score === undefined || score === null) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-surface-100 dark:bg-navy-800 text-surface-500">
        <Clock size={10} /> Unscored
      </span>
    );
  }
  const val = score * 100;
  if (val >= 76) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-red-100 text-red-700 dark:bg-red-950/40 dark:text-red-300">
        <AlertTriangle size={10} /> {val.toFixed(0)} · Critical
      </span>
    );
  }
  if (val >= 51) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-orange-100 text-orange-700 dark:bg-orange-950/40 dark:text-orange-300">
        <AlertCircle size={10} /> {val.toFixed(0)} · High
      </span>
    );
  }
  if (val >= 26) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-amber-100 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">
        <AlertCircle size={10} /> {val.toFixed(0)} · Medium
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
      <CheckCircle size={10} /> {val.toFixed(0)} · Low
    </span>
  );
}

function formatCurrency(num?: number, curr = "USD") {
  if (num === undefined || num === null) return "N/A";
  if (num >= 1_000_000_000) return `${curr} ${(num / 1_000_000_000).toFixed(2)}B`;
  if (num >= 1_000_000) return `${curr} ${(num / 1_000_000).toFixed(2)}M`;
  if (num >= 1_000) return `${curr} ${(num / 1_000).toFixed(1)}K`;
  return `${curr} ${num.toLocaleString()}`;
}

function StatTile({
  icon, label, value, sub, color = "gray",
}: {
  icon: React.ReactNode; label: string; value: string; sub: string; color?: string;
}) {
  const bg: Record<string, string> = {
    emerald: "bg-emerald-50/80 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-800/40 text-emerald-900 dark:text-emerald-200",
    amber: "bg-amber-50/80 dark:bg-amber-950/20 border-amber-200 dark:border-amber-800/40 text-amber-900 dark:text-amber-200",
    indigo: "bg-indigo-50/80 dark:bg-indigo-950/20 border-indigo-200 dark:border-indigo-800/40 text-indigo-900 dark:text-indigo-200",
    violet: "bg-violet-50/80 dark:bg-violet-950/20 border-violet-200 dark:border-violet-800/40 text-violet-900 dark:text-violet-200",
    blue: "bg-blue-50/80 dark:bg-blue-950/20 border-blue-200 dark:border-blue-800/40 text-blue-900 dark:text-blue-200",
    red: "bg-red-50/80 dark:bg-red-950/20 border-red-200 dark:border-red-800/40 text-red-900 dark:text-red-200",
    gray: "bg-surface-50 dark:bg-navy-800/60 border-surface-200 dark:border-navy-700 text-surface-900 dark:text-navy-100",
  };
  return (
    <div className={`rounded-xl border p-3.5 backdrop-blur-sm ${bg[color] ?? bg.gray}`}>
      <div className="flex items-center gap-1.5 mb-1.5">
        {icon}
        <span className="text-[10px] font-bold uppercase tracking-wider text-surface-500 dark:text-navy-400">{label}</span>
      </div>
      <p className="text-xl font-data font-black">{value}</p>
      <p className="text-[10px] text-surface-400 dark:text-navy-500 mt-0.5">{sub}</p>
    </div>
  );
}

function ScoringBanner({ analytics }: { analytics: AnalyticsSummary | null }) {
  if (!analytics) return null;
  const unscored = analytics.unscored_count ?? 0;
  const total = analytics.total_tenders ?? 0;
  const scored = total - unscored;
  const pct = total > 0 ? Math.round((scored / total) * 100) : 0;

  return (
    <div className="rounded-2xl border border-surface-200 dark:border-navy-700/80 p-4 bg-white/70 dark:bg-navy-900/70 backdrop-blur-md space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShieldCheck size={16} className="text-indigo-500" />
          <span className="text-xs font-bold text-surface-800 dark:text-navy-200">System Anomaly Engine Coverage</span>
        </div>
        <span className="text-xs font-data font-black text-indigo-600 dark:text-indigo-400">{pct}% Audited</span>
      </div>
      <div className="h-2 rounded-full bg-surface-100 dark:bg-navy-800 overflow-hidden">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 shadow-glow-indigo"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.8, ease: "easeOut" }}
        />
      </div>
      <div className="flex items-center justify-between text-[11px] text-surface-500 dark:text-navy-400">
        <span>{scored.toLocaleString()} scored of {total.toLocaleString()} total tenders in system</span>
        {unscored > 0 && (
          <span className="flex items-center gap-1 text-amber-600 dark:text-amber-400 font-semibold">
            <Clock size={11} /> {unscored.toLocaleString()} pending audit
          </span>
        )}
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Embedded Uploaded Records Table
// ─────────────────────────────────────────────────────────────────────────────

function ContainedRecordsTable({
  sheet,
  records = [],
}: {
  sheet: string;
  records?: IngestedRecordItem[];
}) {
  const [filterText, setFilterText] = useState("");
  const [limit, setLimit] = useState(15);

  const filtered = records.filter(r => {
    if (!filterText.trim()) return true;
    const q = filterText.toLowerCase();
    return (
      (r.title && r.title.toLowerCase().includes(q)) ||
      (r.department && r.department.toLowerCase().includes(q)) ||
      (r.tender_title && r.tender_title.toLowerCase().includes(q)) ||
      (r.vendor_name && r.vendor_name.toLowerCase().includes(q)) ||
      (r.name && r.name.toLowerCase().includes(q)) ||
      (r.registration_number && r.registration_number.toLowerCase().includes(q))
    );
  });

  if (!records || records.length === 0) {
    return (
      <div className="p-6 text-center bg-surface-50 dark:bg-navy-800/40 rounded-xl border border-surface-200 dark:border-navy-700">
        <p className="text-xs text-surface-500">Record preview cataloging for this batch is processed. Use registry links below to inspect full records.</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-surface-800 dark:text-navy-200 flex items-center gap-1.5">
            <ListFilter size={14} className="text-indigo-500" /> Contained {SHEET_LABELS[sheet]} in this Upload ({records.length})
          </span>
        </div>
        <div className="relative w-full sm:w-56">
          <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400" />
          <input
            type="text"
            placeholder={`Filter ${SHEET_LABELS[sheet]}…`}
            value={filterText}
            onChange={e => setFilterText(e.target.value)}
            className="input text-xs pl-7 py-1 rounded-lg"
          />
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-surface-200 dark:border-navy-700 bg-white dark:bg-navy-900 shadow-sm max-h-80 overflow-y-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-surface-50 dark:bg-navy-800/80 border-b border-surface-200 dark:border-navy-700 text-[11px] font-bold text-surface-500 uppercase tracking-wider sticky top-0 z-10">
              {sheet === "tenders" && (
                <>
                  <th className="py-2.5 px-3">Tender Title</th>
                  <th className="py-2.5 px-3">Department</th>
                  <th className="py-2.5 px-3">Est. Value</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Risk Assessment</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </>
              )}
              {sheet === "bids" && (
                <>
                  <th className="py-2.5 px-3">Tender Target</th>
                  <th className="py-2.5 px-3">Bidder Firm</th>
                  <th className="py-2.5 px-3">Bid Amount</th>
                  <th className="py-2.5 px-3">Outcome</th>
                  <th className="py-2.5 px-3">Submission</th>
                </>
              )}
              {sheet === "vendors" && (
                <>
                  <th className="py-2.5 px-3">Vendor / Contractor</th>
                  <th className="py-2.5 px-3">Reg Number</th>
                  <th className="py-2.5 px-3">Email Contact</th>
                  <th className="py-2.5 px-3">Directors</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </>
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
            {filtered.slice(0, limit).map((rec, idx) => (
              <tr key={idx} className="hover:bg-surface-50 dark:hover:bg-navy-800/50 transition-colors">
                {sheet === "tenders" && (
                  <>
                    <td className="py-2.5 px-3 font-semibold text-surface-900 dark:text-navy-100 max-w-xs truncate">
                      {rec.title}
                    </td>
                    <td className="py-2.5 px-3 text-surface-600 dark:text-navy-300">
                      {rec.department || "Unspecified"}
                    </td>
                    <td className="py-2.5 px-3 font-mono font-bold text-surface-800 dark:text-navy-200">
                      {formatCurrency(rec.estimated_value, rec.currency || "USD")}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className="capitalize px-2 py-0.5 rounded text-[10px] font-bold bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300">
                        {rec.status || "open"}
                      </span>
                    </td>
                    <td className="py-2.5 px-3">
                      {riskBadge(rec.risk_score)}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      {rec.id && (
                        <Link
                          to={`/tenders/${rec.id}`}
                          className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-bold text-[11px]"
                        >
                          <Eye size={12} /> View
                        </Link>
                      )}
                    </td>
                  </>
                )}

                {sheet === "bids" && (
                  <>
                    <td className="py-2.5 px-3 font-semibold text-surface-900 dark:text-navy-100 max-w-xs truncate">
                      {rec.tender_title || `Tender #${rec.tender_id}`}
                    </td>
                    <td className="py-2.5 px-3 text-surface-700 dark:text-navy-200 font-medium">
                      {rec.vendor_name || `Vendor #${rec.vendor_id}`}
                    </td>
                    <td className="py-2.5 px-3 font-mono font-bold text-surface-900 dark:text-navy-100">
                      {formatCurrency(rec.bid_amount)}
                    </td>
                    <td className="py-2.5 px-3">
                      {rec.is_winner ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
                          <Check size={10} /> Winner
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-surface-100 text-surface-500">
                          Participant
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-surface-400 text-[11px]">
                      {rec.submission_date || "N/A"}
                    </td>
                  </>
                )}

                {sheet === "vendors" && (
                  <>
                    <td className="py-2.5 px-3 font-bold text-surface-900 dark:text-navy-100">
                      {rec.name}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-surface-600 dark:text-navy-300">
                      {rec.registration_number}
                    </td>
                    <td className="py-2.5 px-3 text-surface-500">
                      {rec.contact_email || "None recorded"}
                    </td>
                    <td className="py-2.5 px-3">
                      {rec.directors && rec.directors.length > 0 ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono bg-violet-100 dark:bg-violet-950/40 text-violet-700 dark:text-violet-300">
                          {rec.directors.length} Director{rec.directors.length > 1 ? "s" : ""}
                        </span>
                      ) : (
                        <span className="text-surface-400 text-[10px]">Unspecified</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      {rec.id && (
                        <Link
                          to={`/vendors/${rec.id}`}
                          className="inline-flex items-center gap-1 text-teal-600 dark:text-teal-400 hover:underline font-bold text-[11px]"
                        >
                          <Users size={12} /> Profile
                        </Link>
                      )}
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {filtered.length > limit && (
        <div className="text-center">
          <button
            onClick={() => setLimit(prev => prev + 25)}
            className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-bold"
          >
            Show more records ({filtered.length - limit} remaining)…
          </button>
        </div>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// History Record Card Component
// ─────────────────────────────────────────────────────────────────────────────

function HistoryRecordCard({
  item,
  index,
  isExpanded,
  onToggle,
  onDelete,
  onScoreBatch,
}: {
  item: IngestHistoryItem;
  index: number;
  isExpanded: boolean;
  onToggle: () => void;
  onDelete: (id: number) => void;
  onScoreBatch: (tenderIds?: number[]) => void;
}) {
  const [activeTab, setActiveTab] = useState<"records" | "analysis" | "quarantine">("records");
  const accepted = item.accepted_tenders + item.accepted_bids + item.accepted_vendors;
  const quarantined = item.quarantined_rows;
  const total = item.total_rows;
  const pctOk = total > 0 ? Math.round((accepted / total) * 100) : 100;
  const hasIssues = quarantined > 0;
  const analysis = item.analysis;
  const risk = analysis?.risk_analysis;

  const exportJSON = () => {
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(item, null, 2));
    const dl = document.createElement("a");
    dl.setAttribute("href", dataStr);
    dl.setAttribute("download", `ingest_audit_${item.sheet}_${item.id}.json`);
    dl.click();
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12, scale: 0.99 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ delay: index * 0.03, duration: 0.25 }}
      className={`rounded-2xl border overflow-hidden shadow-md transition-shadow backdrop-blur-md ${
        hasIssues
          ? "border-amber-200 dark:border-amber-800/40 bg-white dark:bg-navy-900"
          : "border-emerald-200 dark:border-emerald-800/30 bg-white dark:bg-navy-900"
      }`}
    >
      {/* Header */}
      <div
        onClick={onToggle}
        className={`px-5 py-4 flex items-center justify-between gap-4 cursor-pointer select-none transition-colors ${
          hasIssues
            ? "bg-amber-50/60 hover:bg-amber-50/90 dark:bg-amber-950/20 dark:hover:bg-amber-950/30"
            : "bg-emerald-50/60 hover:bg-emerald-50/90 dark:bg-emerald-950/20 dark:hover:bg-emerald-950/30"
        }`}
      >
        <div className="flex items-center gap-3.5 min-w-0">
          <div className={`p-2.5 rounded-xl flex-shrink-0 ${hasIssues ? "bg-amber-100 dark:bg-amber-800/30 text-amber-600 dark:text-amber-400" : "bg-emerald-100 dark:bg-emerald-800/30 text-emerald-600 dark:text-emerald-400"}`}>
            {item.source_file.endsWith(".xlsx") || item.source_file.endsWith(".xls") ? (
              <FileSpreadsheet size={18} />
            ) : hasIssues ? (
              <AlertTriangle size={18} />
            ) : (
              <CheckCircle size={18} />
            )}
          </div>

          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-bold text-surface-900 dark:text-navy-100 truncate max-w-xs sm:max-w-sm">
                {item.source_file}
              </span>
              <span
                className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                  item.sheet === "tenders"
                    ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300"
                    : item.sheet === "bids"
                    ? "bg-violet-100 text-violet-700 dark:bg-violet-900/40 dark:text-violet-300"
                    : "bg-teal-100 text-teal-700 dark:bg-teal-900/40 dark:text-teal-300"
                }`}
              >
                {SHEET_ICONS[item.sheet]}&nbsp;{SHEET_LABELS[item.sheet]}
              </span>
              <span className="text-[10px] font-mono text-surface-400 dark:text-navy-500 bg-surface-100 dark:bg-navy-800 px-2 py-0.5 rounded">
                Log #{item.id}
              </span>
            </div>
            <p className="text-[11px] text-surface-500 dark:text-navy-400 mt-0.5 font-data flex items-center gap-2 flex-wrap">
              <span>{new Date(item.created_at).toLocaleString([], { dateStyle: "short", timeStyle: "short" })}</span>
              <span>&middot;</span>
              <span>{total} row{total !== 1 ? "s" : ""}</span>
              {item.sheet === "tenders" && risk && risk.scored_count > 0 && (
                <>
                  <span>&middot;</span>
                  <span className="font-bold text-indigo-600 dark:text-indigo-400">
                    Avg Risk: {risk.avg_risk_score.toFixed(0)}/100 ({risk.scored_count} scored)
                  </span>
                </>
              )}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-shrink-0">
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300 text-xs font-bold font-data">
            <CheckCircle size={11} /> {accepted} accepted
          </span>
          {quarantined > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 text-xs font-bold font-data">
              <AlertTriangle size={11} /> {quarantined} quarantined
            </span>
          )}
          {isExpanded ? <ChevronUp size={18} className="text-surface-400" /> : <ChevronDown size={18} className="text-surface-400" />}
        </div>
      </div>

      {/* Progress line */}
      <div className="h-1 bg-surface-100 dark:bg-navy-800">
        <motion.div
          className={`h-full ${hasIssues ? "bg-amber-400" : "bg-emerald-500"}`}
          initial={{ width: 0 }}
          animate={{ width: `${pctOk}%` }}
          transition={{ duration: 0.5, ease: "easeOut" }}
        />
      </div>

      {/* Expanded View */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="p-5 space-y-4 bg-white/95 dark:bg-navy-900/95 backdrop-blur-md">
              {/* Tab Navigation */}
              <div className="flex items-center justify-between border-b border-surface-200 dark:border-navy-700 pb-2.5 flex-wrap gap-2">
                <div className="flex gap-1.5">
                  <button
                    onClick={() => setActiveTab("records")}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 ${
                      activeTab === "records"
                        ? "bg-indigo-600 text-white shadow-glow-indigo"
                        : "bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300 hover:bg-surface-200"
                    }`}
                  >
                    <Eye size={13} /> View Contained {SHEET_LABELS[item.sheet]} ({analysis?.records?.length || accepted})
                  </button>
                  <button
                    onClick={() => setActiveTab("analysis")}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 ${
                      activeTab === "analysis"
                        ? "bg-indigo-600 text-white shadow-glow-indigo"
                        : "bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300 hover:bg-surface-200"
                    }`}
                  >
                    <BarChart2 size={13} /> Deep Financial &amp; Risk Intelligence
                  </button>
                  {quarantined > 0 && (
                    <button
                      onClick={() => setActiveTab("quarantine")}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 ${
                        activeTab === "quarantine"
                          ? "bg-amber-600 text-white"
                          : "bg-amber-50 dark:bg-amber-950/30 text-amber-700 dark:text-amber-400 hover:bg-amber-100"
                      }`}
                    >
                      <AlertTriangle size={13} /> Quarantined Rows ({quarantined})
                    </button>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={exportJSON}
                    className="p-1.5 rounded-lg bg-surface-100 dark:bg-navy-800 hover:bg-surface-200 dark:hover:bg-navy-700 text-surface-600 dark:text-navy-300 text-xs font-medium flex items-center gap-1"
                    title="Export Audit JSON"
                  >
                    <Download size={13} /> JSON
                  </button>
                  <button
                    onClick={() => onDelete(item.id)}
                    className="p-1.5 rounded-lg text-red-500 hover:bg-red-50 dark:hover:bg-red-950/30 text-xs font-medium flex items-center gap-1"
                    title="Remove from history"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>

              {/* TAB 1: Contained Records Explorer */}
              {activeTab === "records" && (
                <div className="space-y-4">
                  {/* Prompt for batch scoring if tenders */}
                  {item.sheet === "tenders" && (
                    <div className="rounded-xl border border-indigo-200 dark:border-indigo-800/40 bg-indigo-50/60 dark:bg-indigo-900/20 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="flex items-center gap-2">
                        <Zap size={16} className="text-indigo-500 flex-shrink-0" />
                        <div>
                          <p className="text-xs font-bold text-indigo-900 dark:text-indigo-100">
                            Batch ML Risk Audit for this File ({analysis?.tender_analysis?.ingested_tender_ids?.length || accepted} tenders)
                          </p>
                          <p className="text-[11px] text-indigo-600/80 dark:text-indigo-400/80">
                            {risk && risk.scored_count > 0
                              ? `${risk.scored_count} tenders scored · Average Risk Score: ${risk.avg_risk_score.toFixed(0)}/100`
                              : "Run collusion heuristics and price anomaly detection on these tenders."}
                          </p>
                        </div>
                      </div>
                      <button
                        onClick={() => onScoreBatch(analysis?.tender_analysis?.ingested_tender_ids)}
                        className="btn-primary text-xs px-3.5 py-1.5 flex items-center gap-1.5 shadow-glow-indigo flex-shrink-0"
                      >
                        <Play size={12} /> {risk && risk.scored_count > 0 ? "Re-Score This Batch" : "Score This Batch Now"}
                      </button>
                    </div>
                  )}

                  <ContainedRecordsTable sheet={item.sheet} records={analysis?.records} />
                </div>
              )}

              {/* TAB 2: Deep Financial & Risk Intelligence */}
              {activeTab === "analysis" && (
                <div className="space-y-4">
                  {/* Tenders Analysis */}
                  {item.sheet === "tenders" && (
                    <>
                      {/* Risk Distribution Card */}
                      {risk && (
                        <div className="rounded-xl border border-indigo-200 dark:border-indigo-800/40 bg-indigo-50/50 dark:bg-indigo-950/20 p-4 space-y-3">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
                              <ShieldAlert size={15} className="text-indigo-500" /> Batch Risk Profile Analysis
                            </span>
                            <span className="text-xs font-mono font-bold text-indigo-600 dark:text-indigo-400">
                              {risk.scored_count} of {risk.scored_count + risk.unscored_count} Scored
                            </span>
                          </div>

                          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 pt-1">
                            <div className="p-2.5 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-center">
                              <p className="text-base font-black font-data text-red-600 dark:text-red-400">{risk.risk_distribution.critical}</p>
                              <p className="text-[10px] text-surface-400 uppercase font-bold">Critical Risk</p>
                            </div>
                            <div className="p-2.5 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-center">
                              <p className="text-base font-black font-data text-orange-600 dark:text-orange-400">{risk.risk_distribution.high}</p>
                              <p className="text-[10px] text-surface-400 uppercase font-bold">High Risk</p>
                            </div>
                            <div className="p-2.5 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-center">
                              <p className="text-base font-black font-data text-amber-600 dark:text-amber-400">{risk.risk_distribution.medium}</p>
                              <p className="text-[10px] text-surface-400 uppercase font-bold">Medium Risk</p>
                            </div>
                            <div className="p-2.5 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-center">
                              <p className="text-base font-black font-data text-emerald-600 dark:text-emerald-400">{risk.risk_distribution.low}</p>
                              <p className="text-[10px] text-surface-400 uppercase font-bold">Low Risk</p>
                            </div>
                            <div className="p-2.5 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-center">
                              <p className="text-base font-black font-data text-surface-600 dark:text-navy-300">{risk.risk_distribution.unscored}</p>
                              <p className="text-[10px] text-surface-400 uppercase font-bold">Pending Audit</p>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Financial KPI Grid */}
                      {analysis?.tender_analysis && (
                        <div className="space-y-3">
                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                            <StatTile
                              icon={<DollarSign size={15} className="text-emerald-500" />}
                              label="Pipeline Value"
                              value={formatCurrency(analysis.tender_analysis.total_estimated_value)}
                              sub="Sum of tender estimates"
                              color="emerald"
                            />
                            <StatTile
                              icon={<TrendingUp size={15} className="text-blue-500" />}
                              label="Average Value"
                              value={formatCurrency(analysis.tender_analysis.avg_estimated_value)}
                              sub="Per tender mean"
                              color="blue"
                            />
                            <StatTile
                              icon={<DollarSign size={15} className="text-indigo-500" />}
                              label="Value Range"
                              value={`${formatCurrency(analysis.tender_analysis.min_estimated_value)} - ${formatCurrency(analysis.tender_analysis.max_estimated_value)}`}
                              sub="Min to Max"
                              color="indigo"
                            />
                            <StatTile
                              icon={<Calendar size={15} className="text-violet-500" />}
                              label="Latest Deadline"
                              value={analysis.tender_analysis.latest_deadline ? String(analysis.tender_analysis.latest_deadline) : "N/A"}
                              sub={`From ${analysis.tender_analysis.earliest_published || "N/A"}`}
                              color="violet"
                            />
                          </div>

                          {/* Department Breakdown */}
                          {analysis.tender_analysis.department_breakdown && (
                            <div className="rounded-xl border border-surface-200 dark:border-navy-700 bg-surface-50 dark:bg-navy-800/40 p-4">
                              <p className="text-xs font-bold text-surface-800 dark:text-navy-200 uppercase tracking-wider mb-2.5 flex items-center gap-1.5">
                                <Building size={14} className="text-indigo-500" /> Department Breakdown
                              </p>
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                {Object.entries(analysis.tender_analysis.department_breakdown).map(([dept, count]) => (
                                  <div key={dept} className="flex items-center justify-between px-3 py-2 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-xs">
                                    <span className="font-semibold text-surface-700 dark:text-navy-200 truncate">{dept}</span>
                                    <span className="font-mono font-bold bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 px-2 py-0.5 rounded">{String(count)}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  )}

                  {/* Bids Analysis */}
                  {item.sheet === "bids" && analysis?.bid_analysis && (
                    <div className="space-y-3">
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                        <StatTile
                          icon={<DollarSign size={15} className="text-emerald-500" />}
                          label="Total Bid Sum"
                          value={formatCurrency(analysis.bid_analysis.total_bid_amount)}
                          sub="Sum of submissions"
                          color="emerald"
                        />
                        <StatTile
                          icon={<TrendingUp size={15} className="text-blue-500" />}
                          label="Average Bid"
                          value={formatCurrency(analysis.bid_analysis.avg_bid_amount)}
                          sub="Mean offer price"
                          color="blue"
                        />
                        <StatTile
                          icon={<Users size={15} className="text-violet-500" />}
                          label="Entities Involved"
                          value={`${analysis.bid_analysis.unique_vendors_count} Vendors`}
                          sub={`Across ${analysis.bid_analysis.unique_tenders_count} Tenders`}
                          color="violet"
                        />
                        <StatTile
                          icon={<CheckCircle size={15} className="text-indigo-500" />}
                          label="Awarded Wins"
                          value={`${analysis.bid_analysis.winning_bids_count}`}
                          sub={`${analysis.bid_analysis.win_rate_pct}% win rate`}
                          color="indigo"
                        />
                      </div>
                      <div className="p-3.5 rounded-xl bg-surface-50 dark:bg-navy-800/40 border border-surface-200 dark:border-navy-700 text-xs text-surface-600 dark:text-navy-300">
                        Competition Density: <strong className="font-mono text-indigo-600 dark:text-indigo-400">{analysis.bid_analysis.avg_bids_per_tender}</strong> bids per tender in this submission batch.
                      </div>
                    </div>
                  )}

                  {/* Vendors Analysis */}
                  {item.sheet === "vendors" && analysis?.vendor_analysis && (
                    <div className="space-y-3">
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                        <StatTile
                          icon={<Users size={15} className="text-emerald-500" />}
                          label="New Registrations"
                          value={String(analysis.vendor_analysis.new_vendors_registered)}
                          sub="New entities created"
                          color="emerald"
                        />
                        <StatTile
                          icon={<RefreshCw size={15} className="text-blue-500" />}
                          label="Updated Profiles"
                          value={String(analysis.vendor_analysis.existing_vendors_updated)}
                          sub="Existing registry matches"
                          color="blue"
                        />
                        <StatTile
                          icon={<Building size={15} className="text-violet-500" />}
                          label="Unique Directors"
                          value={String(analysis.vendor_analysis.unique_directors_cataloged)}
                          sub={`${analysis.vendor_analysis.avg_directors_per_vendor} avg/firm`}
                          color="violet"
                        />
                        <StatTile
                          icon={<CheckCircle size={15} className="text-indigo-500" />}
                          label="Email Coverage"
                          value={`${analysis.vendor_analysis.email_contact_coverage_pct}%`}
                          sub={`${analysis.vendor_analysis.vendors_with_email_contact} verified`}
                          color="indigo"
                        />
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* TAB 3: Quarantined Rows Deep Dive */}
              {activeTab === "quarantine" && quarantined > 0 && (
                <div className="space-y-3">
                  <p className="text-xs font-bold text-surface-700 dark:text-navy-300">
                    Flagged Schema and Validation Violations:
                  </p>
                  {analysis?.quarantine_samples && analysis.quarantine_samples.length > 0 ? (
                    <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                      {analysis.quarantine_samples.map((q: any, idx: number) => (
                        <div
                          key={idx}
                          className="rounded-xl border border-amber-200 dark:border-amber-800/50 bg-amber-50/60 dark:bg-amber-950/30 p-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                        >
                          <div className="space-y-0.5">
                            <div className="flex items-center gap-2">
                              <span className="font-mono font-bold bg-amber-200 dark:bg-amber-800 text-amber-900 dark:text-amber-100 px-1.5 py-0.5 rounded text-[10px]">
                                Row #{q.row_index}
                              </span>
                              <span className="font-bold text-amber-900 dark:text-amber-200 capitalize">
                                {q.reason?.replace(/_/g, " ")}
                              </span>
                              {q.title && <span className="text-surface-500 truncate max-w-xs">&ldquo;{q.title}&rdquo;</span>}
                              {q.vendor_name && <span className="text-surface-500 truncate max-w-xs">&ldquo;{q.vendor_name}&rdquo;</span>}
                            </div>
                            <p className="text-[11px] text-amber-700 dark:text-amber-400 font-mono">
                              {q.detail}
                            </p>
                          </div>
                          <span className="text-[10px] uppercase font-bold text-amber-600 bg-amber-100 dark:bg-amber-900/50 px-2 py-0.5 rounded self-start sm:self-center">
                            Quarantined
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="p-3 rounded-lg bg-surface-100 dark:bg-navy-800 text-xs text-surface-500">
                      {(item.quarantine_ids || []).length} records saved to quarantine table for operator review.
                    </div>
                  )}
                </div>
              )}

              {/* Action shortcuts footer */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-surface-200 dark:border-navy-700">
                <div className="flex flex-wrap gap-2">
                  {item.sheet === "tenders" && (
                    <Link to="/tenders" className="btn-ghost text-xs text-indigo-600 dark:text-indigo-400 flex items-center gap-1.5">
                      <FileText size={12} /> Open Tenders Registry <ExternalLink size={10} />
                    </Link>
                  )}
                  {item.sheet === "bids" && (
                    <Link to="/tenders" className="btn-ghost text-xs text-violet-600 dark:text-violet-400 flex items-center gap-1.5">
                      <Gavel size={12} /> View Bids in Registry <ExternalLink size={10} />
                    </Link>
                  )}
                  {item.sheet === "vendors" && (
                    <Link to="/vendors" className="btn-ghost text-xs text-teal-600 dark:text-teal-400 flex items-center gap-1.5">
                      <Users size={12} /> Open Vendor Registry <ExternalLink size={10} />
                    </Link>
                  )}
                </div>
                <button
                  onClick={onToggle}
                  className="text-xs text-surface-400 hover:text-surface-700 dark:hover:text-navy-200 flex items-center gap-1"
                >
                  Collapse Log <ChevronUp size={13} />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Main Upload Component
// ─────────────────────────────────────────────────────────────────────────────

export default function Upload() {
  const { isAdmin } = useAuth();
  if (!isAdmin) return <Navigate to="/dashboard" replace />;

  const [sheet, setSheet] = useState<IngestSheetType>("tenders");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [scoring, setScoring] = useState(false);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);

  // History & Cumulative Stats initialized with localStorage cache for ZERO loss when switching pages
  const [history, setHistory] = useState<IngestHistoryItem[]>(() => {
    try {
      const cached = localStorage.getItem(STORAGE_KEY);
      return cached ? JSON.parse(cached) : [];
    } catch {
      return [];
    }
  });

  const [stats, setStats] = useState<IngestStatsResponse | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyFilter, setHistoryFilter] = useState<"all" | IngestSheetType>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedCardId, setExpandedCardId] = useState<number | null>(null);
  const [provenance, setProvenance] = useState<"user_upload" | "public_dataset" | "verified" | "synthetic">("user_upload");
  const [previewData, setPreviewData] = useState<IngestPreviewResponse | null>(null);
  const [columnMapping, setColumnMapping] = useState<Record<string, string>>({});
  const [pdfPreview, setPdfPreview] = useState<PdfPreviewResponse | null>(null);
  const [pdfTitle, setPdfTitle] = useState("");
  const [pdfDept, setPdfDept] = useState("");
  const [pdfValue, setPdfValue] = useState("");
  const [demoFiles, setDemoFiles] = useState<Array<{ filename: string; size_bytes: number; kind: string }>>([]);
  const [quarantineRows, setQuarantineRows] = useState<QuarantineRecord[]>([]);
  const [editingQuarantineId, setEditingQuarantineId] = useState<number | null>(null);
  const [quarantineJsonEdit, setQuarantineJsonEdit] = useState("");

  const inputRef = useRef<HTMLInputElement>(null);

  // Synchronize history with localStorage whenever it changes
  useEffect(() => {
    try {
      if (history.length > 0) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(history));
      }
    } catch (e) {
      console.warn("Could not write history to localStorage", e);
    }
  }, [history]);

  // Load history, stats, analytics from backend
  const refreshAll = async () => {
    setHistoryLoading(true);
    try {
      const [histData, statsData, anData, demos, qRows] = await Promise.all([
        fetchIngestHistory(historyFilter === "all" ? undefined : historyFilter),
        fetchIngestStats(),
        fetchAnalyticsSummary().catch(() => null),
        fetchDemoFiles().catch(() => ({ files: [] })),
        fetchQuarantineRecords("pending").catch(() => []),
      ]);

      // Unconditionally update history state from backend (even if empty) to keep UI in sync
      setHistory(histData);
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(histData));
      } catch { /* ok */ }
      setStats(statsData);
      if (anData) setAnalytics(anData);
      setDemoFiles(demos.files || []);
      setQuarantineRows(qRows);
    } catch (e: unknown) {
      console.error("Failed to load ingestion history/stats:", e);
    } finally {
      setHistoryLoading(false);
    }
  };

  useEffect(() => {
    refreshAll();
  }, [historyFilter]);

  const pickFile = async (f: File) => {
    setFile(f);
    setPreviewData(null);
    setPdfPreview(null);
    setError(null);
    try {
      if (f.name.toLowerCase().endsWith(".pdf") || sheet === "pdf") {
        setSheet("pdf");
        const p = await previewPdf(f);
        setPdfPreview(p);
        const tField = p.fields.find(x => x.field === "title");
        const dField = p.fields.find(x => x.field === "department");
        const vField = p.fields.find(x => x.field === "estimated_value");
        setPdfTitle(String(tField?.value || f.name.replace(/\.pdf$/i, "")));
        setPdfDept(String(dField?.value || ""));
        setPdfValue(vField?.value != null ? String(vField.value) : "");
      } else {
        const p = await previewUpload(f, sheet);
        setPreviewData(p);
        setColumnMapping(p.suggested_mapping || {});
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to preview file");
    }
  };

  const handleDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const f = e.dataTransfer.files?.[0];
    if (f) pickFile(f);
  };

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      if (sheet === "pdf" || file.name.toLowerCase().endsWith(".pdf")) {
        const created = await confirmPdfIngest(file, {
          title: pdfTitle.trim() || file.name,
          department: pdfDept.trim() || undefined,
          estimated_value: pdfValue ? Number(pdfValue) : undefined,
          provenance,
        });
        toast.success(`PDF Tender #${created.id} confirmed and imported!`);
        setFile(null);
        setPdfPreview(null);
        if (inputRef.current) inputRef.current.value = "";
        refreshAll();
        return;
      }

      const isExcel = /\.(xlsx|xls)$/i.test(file.name);
      const opts = { provenance, columnMapping, idempotentSkip: true };
      const summary = isExcel ? await uploadExcel(file, sheet, opts) : await uploadCSV(file, sheet, opts);
      const accepted = summary.accepted_tenders + summary.accepted_bids + summary.accepted_vendors + (summary.accepted_relationships || 0);

      if (summary.duplicate_skipped) {
        toast.success(`Duplicate file detected (batch ${summary.batch_id}) — skipped re-import.`);
      } else {
        toast.success(`${accepted} rows imported · ${summary.quarantined_rows} quarantined`);
      }

      setFile(null);
      setPreviewData(null);
      if (inputRef.current) inputRef.current.value = "";
      refreshAll();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Upload failed.";
      setError(msg);
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleBatchScore = async (tenderIds?: number[]) => {
    setScoring(true);
    try {
      const r = await batchScore(tenderIds);
      toast.success(`Scored ${r.scored} tender(s) (${r.skipped} skipped).`);
      await refreshAll();
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : "Scoring failed.");
    } finally {
      setScoring(false);
    }
  };

  const handleDeleteHistoryItem = async (id: number) => {
    try {
      await deleteIngestHistory(id);
      setHistory(prev => {
        const updated = prev.filter(item => item.id !== id);
        try { localStorage.setItem(STORAGE_KEY, JSON.stringify(updated)); } catch { /* ok */ }
        return updated;
      });
      toast.success("Log entry deleted");
      fetchIngestStats().then(setStats).catch(() => null);
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : "Failed to delete entry");
    }
  };

  const handleClearHistory = async () => {
    if (!window.confirm("Are you sure you want to clear all upload history logs? Database records will remain intact.")) {
      return;
    }
    try {
      await clearIngestHistory();
      setHistory([]);
      try { localStorage.removeItem(STORAGE_KEY); } catch { /* ok */ }
      toast.success("Upload history cleared");
      fetchIngestStats().then(setStats).catch(() => null);
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : "Failed to clear history");
    }
  };

  // Filter history by search query
  const filteredHistory = history.filter(item => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      item.source_file.toLowerCase().includes(q) ||
      item.sheet.toLowerCase().includes(q) ||
      item.actor.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-8 max-w-4xl relative">
      {/* Ambient background glows */}
      <div className="absolute -top-12 -left-12 w-96 h-96 bg-indigo-500/10 dark:bg-indigo-500/15 rounded-full blur-3xl pointer-events-none animate-blob" />
      <div className="absolute top-72 -right-12 w-96 h-96 bg-purple-500/10 dark:bg-violet-500/15 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-2000" />

      {/* Header */}
      <div className="relative z-10">
        <div className="flex items-center gap-2.5 mb-1">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-glow-indigo">
            <UploadIcon size={18} />
          </div>
          <div>
            <h1 className="page-title text-2xl font-black">Procurement Ingestion &amp; Analytics Hub</h1>
          </div>
        </div>
        <p className="page-subtitle">
          Automated ingestion pipeline, persistent historical audit logs, and deep statistical intelligence for tenders, bids, and vendors.
        </p>
      </div>

      {/* Cumulative Ingestion Statistics Bar */}
      {stats && (
        <motion.div variants={fadeUp} initial="hidden" animate="visible" className="grid grid-cols-2 sm:grid-cols-4 gap-3 relative z-10">
          <StatTile
            icon={<Layers size={16} className="text-indigo-500" />}
            label="Upload Runs"
            value={String(stats.total_uploads)}
            sub={`${stats.cumulative_rows.toLocaleString()} total rows`}
            color="indigo"
          />
          <StatTile
            icon={<FileText size={16} className="text-emerald-500" />}
            label="Tenders Imported"
            value={String(stats.accepted_tenders.toLocaleString())}
            sub="Valid tender records"
            color="emerald"
          />
          <StatTile
            icon={<Gavel size={16} className="text-violet-500" />}
            label="Bids &amp; Vendors"
            value={`${stats.accepted_bids} / ${stats.accepted_vendors}`}
            sub="Bids / Vendors imported"
            color="violet"
          />
          <StatTile
            icon={<CheckCircle size={16} className="text-blue-500" />}
            label="Quality Pass Rate"
            value={`${stats.overall_quality_pct}%`}
            sub={`${stats.total_quarantined} quarantined`}
            color="blue"
          />
        </motion.div>
      )}

      {/* Upload card */}
      <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated space-y-5 relative z-10 backdrop-blur-md">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <label className="label mb-0">Select Import Target</label>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-surface-500">Provenance:</span>
              <select
                value={provenance}
                onChange={(e) => setProvenance(e.target.value as any)}
                className="input py-1 px-2 text-xs w-40"
              >
                <option value="user_upload">User Upload</option>
                <option value="public_dataset">Public Dataset</option>
                <option value="verified">Verified Record</option>
                <option value="synthetic">Synthetic Demo</option>
              </select>
            </div>
          </div>
          <div className="flex gap-2 flex-wrap">
            {(["tenders", "vendors", "bids", "vendor_relationships", "historical_awards", "multi_sheet", "pdf"] as IngestSheetType[]).map(s => (
              <motion.button
                key={s}
                whileTap={{ scale: 0.96 }}
                onClick={() => setSheet(s)}
                className={`flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border transition-all ${
                  sheet === s
                    ? "bg-indigo-600 text-white border-indigo-600 shadow-glow-indigo"
                    : "bg-surface-50 dark:bg-navy-800 text-surface-600 dark:text-navy-300 border-surface-200 dark:border-navy-700 hover:border-indigo-400"
                }`}
              >
                {SHEET_ICONS[s]} {SHEET_LABELS[s]}
              </motion.button>
            ))}
          </div>
        </div>

        {/* Templates & Demo Datasets Quick Download Bar */}
        <div className="p-3.5 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 space-y-2.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-surface-700 dark:text-navy-200 flex items-center gap-1.5">
              <Download size={13} className="text-indigo-500" /> Downloadable Templates:
            </span>
            <div className="flex flex-wrap gap-1.5">
              {["tenders", "vendors", "bids", "vendor_relationships", "historical_awards", "boq_items"].map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => downloadTemplate(t, "csv")}
                  className="px-2 py-1 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 hover:border-indigo-500 font-mono text-[11px]"
                >
                  {t}.csv
                </button>
              ))}
              <button
                type="button"
                onClick={() => downloadTemplate("multi_sheet", "xlsx")}
                className="px-2.5 py-1 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/30 font-semibold text-[11px]"
              >
                TenderGuard_Procurement_Template.xlsx
              </button>
            </div>
          </div>

          {demoFiles.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-surface-200 dark:border-navy-700">
              <span className="font-bold text-surface-600 dark:text-navy-300 mr-1">Demo Datasets:</span>
              {demoFiles.map((df) => (
                <button
                  key={df.filename}
                  type="button"
                  onClick={() => downloadDemoFile(df.filename)}
                  className="px-2 py-0.5 rounded bg-surface-100 dark:bg-navy-900 hover:bg-indigo-500/10 border border-surface-200 dark:border-navy-700 text-[10px] font-mono"
                >
                  {df.filename}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Dropzone with animated breathing ring */}
        <div
          onDragOver={e => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          className={`rounded-2xl border-2 border-dashed p-10 text-center cursor-pointer transition-all duration-300 relative overflow-hidden ${
            dragOver
              ? "border-indigo-500 bg-indigo-500/10 scale-[1.01] shadow-glow-indigo"
              : file
              ? "border-indigo-400 bg-indigo-50/50 dark:bg-indigo-950/20"
              : "border-surface-200 dark:border-navy-700 hover:border-indigo-400 hover:bg-surface-50 dark:hover:bg-navy-800/40"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".csv,.xlsx,.xls,.pdf"
            onChange={(e: ChangeEvent<HTMLInputElement>) => { const f = e.target.files?.[0]; if (f) pickFile(f); }}
            className="hidden"
          />
          <motion.div
            animate={{ y: file ? 0 : [0, -4, 0] }}
            transition={{ repeat: Infinity, duration: 2.5, ease: "easeInOut" }}
            className="inline-block mb-3"
          >
            <div className={`p-4 rounded-2xl ${file ? "bg-indigo-600 text-white shadow-glow-indigo" : "bg-surface-100 dark:bg-navy-800 text-surface-400 dark:text-navy-400"}`}>
              <UploadIcon size={28} />
            </div>
          </motion.div>

          {file ? (
            <div>
              <p className="text-sm font-bold text-indigo-600 dark:text-indigo-400">{file.name}</p>
              <p className="text-xs text-surface-400 dark:text-navy-500 mt-1 font-data">{(file.size / 1024).toFixed(1)} KB &middot; Ready to import and analyse</p>
            </div>
          ) : (
            <div>
              <p className="text-sm font-semibold text-surface-700 dark:text-navy-200">
                Drag &amp; drop your data file, or <span className="text-indigo-600 dark:text-indigo-400 underline font-bold">browse computer</span>
              </p>
              <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">Accepts CSV and Excel (.xlsx, .xls) files</p>
            </div>
          )}
        </div>

        {/* Required columns schema pill tags */}
        {(REQUIRED_COLS[sheet] || []).length > 0 && (
          <div className="rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 p-3.5">
            <p className="label mb-2">Schema attributes for {SHEET_LABELS[sheet] || sheet}</p>
            <div className="flex flex-wrap gap-1.5">
              {(REQUIRED_COLS[sheet] || []).map(({ col, note }) => (
                <span
                  key={col}
                  className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 text-[11px] font-mono font-semibold text-surface-700 dark:text-navy-300"
                >
                  {col}
                  {note && <span className="text-[10px] text-surface-400 dark:text-navy-500 font-normal">({note})</span>}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* CSV / Excel File Preview & Column Mapping */}
        {previewData && (
          <div className="rounded-xl bg-indigo-500/5 border border-indigo-500/20 p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <span className="font-bold text-indigo-600 dark:text-indigo-400">
                File Preview: {previewData.total_rows} rows · Sheets: {previewData.available_sheets.join(", ")}
              </span>
              {previewData.already_imported && (
                <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-600 font-semibold">
                  Already imported (batch {previewData.existing_batch_id})
                </span>
              )}
            </div>
            {previewData.missing_required_columns.length > 0 && (
              <p className="text-amber-600 dark:text-amber-400 font-semibold">
                Missing required columns (map below if named differently): {previewData.missing_required_columns.join(", ")}
              </p>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
              {previewData.columns.slice(0, 9).map((col) => (
                <div key={col} className="flex items-center gap-1.5 bg-white dark:bg-navy-900 px-2 py-1 rounded border border-surface-200 dark:border-navy-700">
                  <span className="font-mono truncate flex-1">{col}</span>
                  <span>→</span>
                  <select
                    value={columnMapping[col] || col}
                    onChange={(e) => setColumnMapping(prev => ({ ...prev, [col]: e.target.value }))}
                    className="bg-transparent font-mono text-[11px] text-indigo-600 dark:text-indigo-400"
                  >
                    <option value={col}>{col}</option>
                    {previewData.expected_columns.map(exp => (
                      <option key={exp} value={exp}>{exp}</option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* PDF Preview & Manual Confirmation */}
        {pdfPreview && (
          <div className="rounded-xl bg-indigo-500/5 border border-indigo-500/20 p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-bold text-indigo-600 dark:text-indigo-400">
                PDF Extraction Preview ({pdfPreview.extraction_method.toUpperCase()} · {pdfPreview.pages} page(s))
              </span>
              <span className="text-[11px] text-surface-500">Confirm extracted fields before importing</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <div>
                <label className="label text-[11px]">Confirmed Title</label>
                <input className="input text-xs" value={pdfTitle} onChange={e => setPdfTitle(e.target.value)} />
              </div>
              <div>
                <label className="label text-[11px]">Department</label>
                <input className="input text-xs" value={pdfDept} onChange={e => setPdfDept(e.target.value)} />
              </div>
              <div>
                <label className="label text-[11px]">Estimated Value</label>
                <input className="input text-xs" type="number" value={pdfValue} onChange={e => setPdfValue(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5 max-h-40 overflow-y-auto">
              {pdfPreview.fields.map((f) => (
                <div key={f.field} className="p-2 rounded bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 flex items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold">{f.field}</span>:{" "}
                    <span className="text-surface-700 dark:text-navy-200">{Array.isArray(f.value) ? f.value.join(", ") : String(f.value ?? "—")}</span>
                    {f.source_text && <p className="text-[10px] text-surface-400 truncate max-w-md">Source (p.{f.page || 1}): {f.source_text}</p>}
                  </div>
                  <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/10 text-indigo-500">
                    {Math.round(f.confidence * 100)}% conf
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 dark:bg-red-950/20 px-4 py-3 text-sm text-red-700 dark:text-red-300 flex items-center gap-2.5">
            <AlertCircle size={16} /> {error}
          </div>
        )}

        <div className="flex gap-3 pt-1">
          <motion.button
            whileTap={{ scale: 0.95 }}
            onClick={handleUpload}
            disabled={!file || loading}
            className="btn-primary disabled:opacity-50 flex items-center gap-2 px-5 py-2.5"
          >
            {loading ? (
              <>
                <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                Ingesting &amp; Analysing Dataset…
              </>
            ) : (
              <>
                <UploadIcon size={15} /> Upload &amp; Analyse
              </>
            )}
          </motion.button>
          {file && (
            <button
              onClick={() => { setFile(null); if (inputRef.current) inputRef.current.value = ""; }}
              className="btn-ghost flex items-center gap-1.5 text-surface-500"
            >
              <X size={14} /> Clear Selection
            </button>
          )}
        </div>
      </motion.div>

      {/* Batch scoring panel */}
      <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated space-y-4 relative z-10 backdrop-blur-md">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h3 className="text-sm font-bold text-surface-800 dark:text-navy-100 flex items-center gap-2">
              <ShieldAlert size={16} className="text-indigo-500" />
              Automated Batch Collusion &amp; Risk Scoring
            </h3>
            <p className="text-xs text-surface-500 dark:text-navy-400 mt-1">
              Runs price anomaly detection, bidder network mapping, and collusion heuristics across all unscored tenders.
            </p>
          </div>
          <motion.button
            whileTap={{ scale: 0.95 }}
            onClick={() => handleBatchScore()}
            disabled={scoring}
            className="flex-shrink-0 btn-primary disabled:opacity-50 flex items-center gap-2"
          >
            {scoring ? (
              <>
                <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                Scoring Engine Running…
              </>
            ) : (
              <>
                <Play size={14} /> Run Batch Risk Audit
              </>
            )}
          </motion.button>
        </div>
        <ScoringBanner analytics={analytics} />
      </motion.div>

      {/* Quarantine Management & Correction */}
      <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated space-y-4 relative z-10">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-surface-800 dark:text-navy-100 flex items-center gap-2">
              <AlertTriangle size={16} className="text-amber-500" />
              Quarantine Queue ({quarantineRows.length} pending)
            </h3>
            <p className="text-xs text-surface-500 dark:text-navy-400 mt-0.5">
              Rows that failed schema, reference, or date validation. Edit &amp; re-import or export as CSV.
            </p>
          </div>
          <button
            type="button"
            onClick={() => exportQuarantineCsv("pending")}
            className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
          >
            <Download size={13} /> Export Invalid-Record Report (CSV)
          </button>
        </div>

        {quarantineRows.length > 0 && (
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {quarantineRows.slice(0, 15).map((qr) => (
              <div key={qr.id} className="p-3 rounded-xl bg-amber-500/5 border border-amber-500/20 text-xs space-y-2">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div>
                    <span className="font-mono font-bold text-amber-600">#{qr.id} ({qr.entity_type})</span>
                    <span className="ml-2 text-surface-600 dark:text-navy-300">{qr.reason_detail}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingQuarantineId(editingQuarantineId === qr.id ? null : qr.id);
                      setQuarantineJsonEdit(JSON.stringify(qr.raw_data, null, 2));
                    }}
                    className="px-2.5 py-1 rounded-lg bg-indigo-500/10 text-indigo-500 font-semibold text-[11px]"
                  >
                    {editingQuarantineId === qr.id ? "Cancel" : "Fix & Re-Import"}
                  </button>
                </div>
                {editingQuarantineId === qr.id && (
                  <div className="space-y-2">
                    <textarea
                      rows={4}
                      value={quarantineJsonEdit}
                      onChange={e => setQuarantineJsonEdit(e.target.value)}
                      className="input font-mono text-[11px] w-full"
                    />
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const parsed = JSON.parse(quarantineJsonEdit);
                          await resolveQuarantineRecord(qr.id, parsed);
                          toast.success(`Quarantine #${qr.id} resolved and imported!`);
                          setEditingQuarantineId(null);
                          refreshAll();
                        } catch (err) {
                          toast.error(err instanceof Error ? err.message : "Resolution failed");
                        }
                      }}
                      className="btn-primary text-xs px-3 py-1.5"
                    >
                      Validate &amp; Commit Row
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </motion.div>

      {/* ─────────────────────────────────────────────────────────────────────────────
          PERSISTENT INGESTION HISTORY & DEEP ANALYSIS SECTION
      ───────────────────────────────────────────────────────────────────────────── */}
      <motion.div variants={fadeUp} initial="hidden" animate="visible" className="space-y-4 relative z-10">
        {/* Section Title & Filter Controls */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-black text-surface-900 dark:text-navy-100 flex items-center gap-2">
              <Activity size={18} className="text-indigo-500" />
              Persistent Ingestion History &amp; Contained Records
            </h2>
            <p className="text-xs text-surface-500 dark:text-navy-400">
              Complete persistent archive of uploaded datasets with contained tenders, bids, vendors, and risk score intelligence.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={refreshAll}
              disabled={historyLoading}
              className="btn-secondary text-xs px-2.5 py-1.5 flex items-center gap-1.5"
              title="Refresh history"
            >
              <RefreshCw size={13} className={historyLoading ? "animate-spin" : ""} />
              Refresh
            </button>
            {history.length > 0 && (
              <button
                onClick={handleClearHistory}
                className="btn-ghost text-xs text-red-500 hover:bg-red-50 dark:hover:bg-red-950/30 px-2.5 py-1.5 flex items-center gap-1"
                title="Clear all logs"
              >
                <Trash2 size={13} /> Clear
              </button>
            )}
          </div>
        </div>

        {/* Filter bar: Sheet types + Search Input */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-surface-50 dark:bg-navy-800/60 p-2.5 rounded-2xl border border-surface-200 dark:border-navy-700">
          <div className="flex items-center gap-1.5 w-full sm:w-auto overflow-x-auto pb-1 sm:pb-0">
            {(["all", "tenders", "bids", "vendors"] as const).map(tab => (
              <button
                key={tab}
                onClick={() => setHistoryFilter(tab)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all capitalize whitespace-nowrap ${
                  historyFilter === tab
                    ? "bg-white dark:bg-navy-700 text-indigo-600 dark:text-indigo-400 shadow-sm border border-surface-200 dark:border-navy-600"
                    : "text-surface-600 dark:text-navy-300 hover:bg-surface-100 dark:hover:bg-navy-700/60"
                }`}
              >
                {tab === "all" ? "All Datasets" : SHEET_LABELS[tab]}
              </button>
            ))}
          </div>

          <div className="relative w-full sm:w-64">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-surface-400" />
            <input
              type="text"
              placeholder="Search filename or user…"
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="input text-xs pl-8 py-1.5 rounded-xl"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-600"
              >
                <X size={12} />
              </button>
            )}
          </div>
        </div>

        {/* History records list */}
        <AnimatePresence>
          {filteredHistory.length > 0 ? (
            <div className="space-y-3.5">
              {filteredHistory.map((item, i) => (
                <HistoryRecordCard
                  key={item.id}
                  item={item}
                  index={i}
                  isExpanded={expandedCardId === item.id}
                  onToggle={() => setExpandedCardId(prev => (prev === item.id ? null : item.id))}
                  onDelete={handleDeleteHistoryItem}
                  onScoreBatch={handleBatchScore}
                />
              ))}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-surface-200 dark:border-navy-700 p-12 text-center space-y-3">
              <div className="w-12 h-12 rounded-2xl bg-surface-100 dark:bg-navy-800 text-surface-400 flex items-center justify-center mx-auto">
                <FileText size={22} />
              </div>
              <div>
                <p className="text-sm font-bold text-surface-700 dark:text-navy-200">
                  {historyFilter !== "all" || searchQuery
                    ? "No matching ingestion records found"
                    : "No datasets ingested yet"}
                </p>
                <p className="text-xs text-surface-400 dark:text-navy-500 mt-1 max-w-sm mx-auto">
                  {historyFilter !== "all" || searchQuery
                    ? "Try adjusting your filter or search criteria."
                    : "Upload a CSV or Excel file above to begin ingesting tenders, bids, or vendors with automatic quality audits."}
                </p>
              </div>
            </div>
          )}
        </AnimatePresence>
      </motion.div>
    </div>
  );
}
