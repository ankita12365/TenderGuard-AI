import { useState, useEffect, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Inbox, ShieldAlert, CheckCircle2, Clock, AlertTriangle,
  FileText, ExternalLink, RefreshCw, Send, X, Building2, UserCheck, Filter
} from "lucide-react";
import toast from "react-hot-toast";
import { fetchReviewQueue, updateTenderReviewStatus } from "@/services/api";
import type { ReviewQueueItem } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import RiskBadge from "@/components/RiskBadge";
import ExaminerDemoBanner, { type DemoScript } from "@/components/ExaminerDemoBanner";
import { Link } from "react-router-dom";

export default function ReviewQueue() {
  const [items, setItems] = useState<ReviewQueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [filterStatus, setFilterStatus] = useState<string>("ALL");
  const [selectedDept, setSelectedDept] = useState<string>("ALL");
  const [selectedTenderId, setSelectedTenderId] = useState<string>("ALL");
  const [minRiskThreshold, setMinRiskThreshold] = useState<number>(0);

  const [selectedItem, setSelectedItem] = useState<ReviewQueueItem | null>(null);
  const [actionStatus, setActionStatus] = useState<string>("UNDER_INVESTIGATION");
  const [caseNotes, setCaseNotes] = useState("");
  const [updating, setUpdating] = useState(false);

  const loadQueue = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchReviewQueue(50);
      setItems(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load review queue");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue();
  }, []);

  // Unique departments for dropdown
  const departments = useMemo(() => {
    const set = new Set<string>();
    items.forEach(i => {
      if (i.department) set.add(i.department);
    });
    return Array.from(set).sort();
  }, [items]);

  // Available tenders in the selected department
  const deptTenders = useMemo(() => {
    return items.filter(i => selectedDept === "ALL" || i.department === selectedDept);
  }, [items, selectedDept]);

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedItem) return;
    try {
      setUpdating(true);
      await updateTenderReviewStatus(selectedItem.tender_id, actionStatus, caseNotes);
      toast.success(`Tender #${selectedItem.tender_id} status updated to ${actionStatus}`);
      setSelectedItem(null);
      setCaseNotes("");
      await loadQueue();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Update failed");
    } finally {
      setUpdating(false);
    }
  };

  const filteredItems = items.filter(item => {
    // Status tab filter
    if (filterStatus !== "ALL") {
      if (filterStatus === "FLAGGED_FOR_AUDIT") {
        if (item.review_status !== "FLAGGED_FOR_AUDIT" && item.review_status !== "pending") return false;
      } else if (item.review_status !== filterStatus) {
        return false;
      }
    }
    // Department dropdown filter
    if (selectedDept !== "ALL" && item.department !== selectedDept) return false;
    // Specific Tender dropdown filter
    if (selectedTenderId !== "ALL" && item.tender_id.toString() !== selectedTenderId) return false;
    // Min Risk filter
    const score100 = item.risk_score <= 1.0 ? item.risk_score * 100 : item.risk_score;
    if (minRiskThreshold > 0 && score100 < minRiskThreshold) return false;

    return true;
  });

  const getStatusCount = (st: string) => {
    const list = items.filter(item => {
      if (selectedDept !== "ALL" && item.department !== selectedDept) return false;
      if (selectedTenderId !== "ALL" && item.tender_id.toString() !== selectedTenderId) return false;
      const score100 = item.risk_score <= 1.0 ? item.risk_score * 100 : item.risk_score;
      if (minRiskThreshold > 0 && score100 < minRiskThreshold) return false;
      return true;
    });

    if (st === "ALL") return list.length;
    if (st === "FLAGGED_FOR_AUDIT") {
      return list.filter(i => i.review_status === "FLAGGED_FOR_AUDIT" || i.review_status === "pending").length;
    }
    return list.filter(i => i.review_status === st).length;
  };

  const REVIEW_QUEUE_DEMO_SCRIPT: DemoScript = {
    pageTitle: "Auditor Triage & Human-in-the-Loop Case Management",
    badge: "Human-in-the-Loop AI",
    whatIsDone: "The system automatically prioritized tenders by risk score and queued them for human auditor review. We selected the top critical tender and opened the case disposition modal to record statutory audit notes.",
    whyDone: "AI should never make unilateral black-box decisions that disqualify vendors or cancel contracts without human oversight. Statutory procurement law requires human-in-the-loop audit justification.",
    useAndImpact: "Enables procurement inspectors to review AI-flagged tenders, mark them as 'Under Investigation' or 'Escalated to Vigilance', and create a legally compliant audit paper trail.",
    examinerScript: "Respected examiners, in high-stakes public governance, AI must remain Human-in-the-Loop. In our Review Queue, the XGBoost engine automatically triages contracts into priority buckets based on composite severity. Auditors can review the flag breakdown, update the statutory disposition (e.g. Under Investigation, Cleared, Escalated), and append signed case notes which are immediately committed to our SHA-256 blockchain ledger.",
  };

  const handleRunDemo = () => {
    setFilterStatus("ALL");
    setSelectedDept("ALL");
    setSelectedTenderId("ALL");
    if (items.length > 0) {
      const top = items.find(i => i.risk_category === "critical" || i.risk_category === "high") || items[0];
      setSelectedItem(top);
      setActionStatus("UNDER_INVESTIGATION");
      setCaseNotes("Auditor Note: Flagged for detailed vigilance review due to price anomaly and shared director links.");
    }
  };

  return (
    <div className="space-y-6">
      {/* 1-Click Examiner Demo Banner */}
      <ExaminerDemoBanner
        script={REVIEW_QUEUE_DEMO_SCRIPT}
        onRunDemo={handleRunDemo}
      />

      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Vigilance Bureau Workflow
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-500/10 text-red-500 border border-red-500/20 flex items-center gap-1">
              <ShieldAlert size={12} /> Statutory Case Triage
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white mt-1">
            Auditor Investigation Review Queue
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
            Prioritized case review workbench for tenders exhibiting Critical and High risk scores, with blockchain-audited statutory status transitions.
          </p>
        </div>

        <button
          onClick={loadQueue}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-surface-100 hover:bg-surface-200 dark:bg-navy-800 dark:hover:bg-navy-700 text-surface-700 dark:text-navy-200 transition-colors shadow-sm"
        >
          <RefreshCw size={14} className={loading ? "animate-spin text-indigo-500" : ""} />
          Refresh Queue
        </button>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Interactive Dropdown Selectors: Department, Tender, Severity */}
      <div className="bg-surface-100/70 dark:bg-navy-900/60 backdrop-blur-md p-4 rounded-2xl border border-surface-200 dark:border-navy-800 shadow-sm space-y-3">
        <div className="flex items-center gap-2 pb-2 border-b border-surface-200 dark:border-navy-800">
          <Filter size={15} className="text-indigo-500" />
          <span className="text-xs font-bold text-surface-900 dark:text-white">
            Auditor Triage Dropdowns (1st Select Department → 2nd Select Tender):
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {/* Department Dropdown */}
          <div>
            <label className="text-[11px] font-semibold text-surface-600 dark:text-navy-300 block mb-1">
              1. Department / Ministry:
            </label>
            <select
              value={selectedDept}
              onChange={e => {
                setSelectedDept(e.target.value);
                setSelectedTenderId("ALL");
              }}
              className="w-full px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Departments ({departments.length} Available)</option>
              {departments.map(d => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          {/* Tender Quick-Select Dropdown */}
          <div>
            <label className="text-[11px] font-semibold text-surface-600 dark:text-navy-300 block mb-1">
              2. Target Tender / Contract:
            </label>
            <select
              value={selectedTenderId}
              onChange={e => setSelectedTenderId(e.target.value)}
              className="w-full px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Tenders in Scope ({deptTenders.length})</option>
              {deptTenders.map(t => {
                const score = Math.round(t.risk_score <= 1.0 ? t.risk_score * 100 : t.risk_score);
                return (
                  <option key={t.tender_id} value={t.tender_id.toString()}>
                    #{t.tender_id} - {t.tender_title.slice(0, 32)}... [{score}%]
                  </option>
                );
              })}
            </select>
          </div>

          {/* Min Risk Severity Filter */}
          <div>
            <label className="text-[11px] font-semibold text-surface-600 dark:text-navy-300 block mb-1">
              3. Minimum Risk Severity:
            </label>
            <select
              value={minRiskThreshold}
              onChange={e => setMinRiskThreshold(Number(e.target.value))}
              className="w-full px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
            >
              <option value={0}>All Risk Levels (≥ 0%)</option>
              <option value={50}>High &amp; Critical (≥ 50%)</option>
              <option value={75}>Critical Tenders Only (≥ 75%)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center gap-2 pb-2">
        {[
          { id: "ALL", label: "ALL" },
          { id: "FLAGGED_FOR_AUDIT", label: "FLAGGED FOR AUDIT" },
          { id: "UNDER_INVESTIGATION", label: "UNDER INVESTIGATION" },
          { id: "ESCALATED_TO_ACB", label: "ESCALATED TO ACB" },
          { id: "CLEARED", label: "CLEARED" },
        ].map(({ id, label }) => {
          const count = getStatusCount(id);
          return (
            <button
              key={id}
              onClick={() => setFilterStatus(id)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5 ${
                filterStatus === id
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "bg-surface-200/60 dark:bg-navy-800/60 text-surface-700 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
              }`}
            >
              <span>{label}</span>
              <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${filterStatus === id ? "bg-white/20 text-white" : "bg-surface-300 dark:bg-navy-700 text-surface-600 dark:text-navy-300"}`}>
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {loading ? (
        <LoadingSpinner message="Loading prioritized vigilance cases..." />
      ) : (
        <div className="space-y-3">
          {filteredItems.length > 0 ? (
            filteredItems.map(item => (
              <div
                key={item.assessment_id}
                className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-4 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-4 transition-all hover:border-surface-300 dark:hover:border-navy-700"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-indigo-500">
                      {item.reference_number}
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wider bg-surface-200 dark:bg-navy-800 text-surface-700 dark:text-navy-300">
                      {item.department}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wide ${
                        item.review_status === "ESCALATED_TO_ACB"
                          ? "bg-red-500 text-white"
                          : item.review_status === "UNDER_INVESTIGATION"
                          ? "bg-amber-500 text-white"
                          : item.review_status === "CLEARED"
                          ? "bg-emerald-500 text-white"
                          : "bg-purple-500/20 text-purple-400 border border-purple-500/30"
                      }`}
                    >
                      {item.review_status.replace(/_/g, " ")}
                    </span>
                  </div>

                  <h3 className="text-sm font-bold text-surface-900 dark:text-white truncate">
                    {item.title}
                  </h3>

                  <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-navy-400">
                    <span>Awardee: <b className="text-surface-700 dark:text-navy-200">{item.winning_vendor}</b></span>
                    <span>•</span>
                    <span>Budget: <b>${item.estimated_value?.toLocaleString() || "Undisclosed"}</b></span>
                    <span>•</span>
                    <span className="italic truncate max-w-xs">{item.reviewer_notes}</span>
                  </div>
                </div>

                <div className="flex items-center gap-3 flex-shrink-0">
                  <RiskBadge level={item.risk_category} score={item.risk_score} />

                  <button
                    onClick={() => { setSelectedItem(item); setCaseNotes(item.reviewer_notes); }}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white transition-all shadow-sm"
                  >
                    Action Case
                  </button>

                  <Link
                    to={`/tenders/${item.tender_id}`}
                    className="p-1.5 rounded-xl text-surface-400 hover:text-surface-700 dark:hover:text-white transition-colors"
                    title="View Full Forensic Dossier"
                  >
                    <ExternalLink size={16} />
                  </Link>
                </div>
              </div>
            ))
          ) : (
            <div className="bg-surface-100/60 dark:bg-navy-900/40 rounded-2xl border border-surface-200 dark:border-navy-800 p-12 text-center text-xs text-surface-400 dark:text-navy-500">
              No procurement tenders matching current filter status.
            </div>
          )}
        </div>
      )}

      {/* Case Action Modal */}
      <AnimatePresence>
        {selectedItem && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-surface-50 dark:bg-navy-900 border border-surface-200 dark:border-navy-800 rounded-2xl p-6 max-w-lg w-full shadow-2xl space-y-4"
            >
              <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800">
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Statutory Case Action — Tender #{selectedItem.tender_id}
                </h3>
                <button onClick={() => setSelectedItem(null)} className="text-surface-400 hover:text-white">
                  <X size={16} />
                </button>
              </div>

              <form onSubmit={handleUpdate} className="space-y-4 text-xs">
                <div>
                  <label className="font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                    Select New Statutory Status
                  </label>
                  <select
                    value={actionStatus}
                    onChange={e => setActionStatus(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-bold"
                  >
                    <option value="UNDER_INVESTIGATION">UNDER_INVESTIGATION (Inquest active)</option>
                    <option value="ESCALATED_TO_ACB">ESCALATED_TO_ACB (Forwarded to Anti-Corruption Bureau)</option>
                    <option value="CLEARED">CLEARED (Legitimate market explanation documented)</option>
                    <option value="FLAGGED_FOR_AUDIT">FLAGGED_FOR_AUDIT (Pending review)</option>
                  </select>
                </div>

                <div>
                  <label className="font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                    Investigator Case Notes (Committed to Blockchain Ledger)
                  </label>
                  <textarea
                    rows={4}
                    required
                    value={caseNotes}
                    onChange={e => setCaseNotes(e.target.value)}
                    placeholder="Document evidentiary findings, subpoena records, or statutory justification..."
                    className="w-full p-3 rounded-xl bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white resize-none"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setSelectedItem(null)}
                    className="px-4 py-2 rounded-xl bg-surface-200 dark:bg-navy-800 text-surface-700 dark:text-navy-300 font-semibold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={updating}
                    className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold"
                  >
                    {updating ? "Committing..." : "Commit Action to Ledger"}
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
