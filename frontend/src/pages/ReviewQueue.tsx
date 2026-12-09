import { useState, useEffect, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Inbox, ShieldAlert, CheckCircle2, Clock, AlertTriangle,
  FileText, ExternalLink, RefreshCw, Send, X, Building2, UserCheck, Filter, Bot
} from "lucide-react";
import toast from "react-hot-toast";
import { fetchReviewQueue, updateTenderReviewStatus, askInvestigationAssistant } from "@/services/api";
import type { ReviewQueueItem } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import RiskBadge from "@/components/RiskBadge";
import InvestigationWorkflowModal, { type InvestigationData } from "@/components/InvestigationWorkflowModal";
import { Link } from "react-router-dom";

export default function ReviewQueue() {
  const [items, setItems] = useState<ReviewQueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [filterStatus, setFilterStatus] = useState<string>("ALL");
  const [selectedDept, setSelectedDept] = useState<string>("ALL");
  const [selectedTenderId, setSelectedTenderId] = useState<string>("ALL");
  const [minRiskThreshold, setMinRiskThreshold] = useState<number>(0);
  const [filterPriority, setFilterPriority] = useState<string>("ALL");
  const [overdueOnly, setOverdueOnly] = useState<boolean>(false);

  const [selectedItem, setSelectedItem] = useState<ReviewQueueItem | null>(null);
  const [actionStatus, setActionStatus] = useState<string>("UNDER_INVESTIGATION");
  const [caseNotes, setCaseNotes] = useState("");
  const [updating, setUpdating] = useState(false);

  const [assistantItem, setAssistantItem] = useState<ReviewQueueItem | null>(null);
  const [assistantQuestion, setAssistantQuestion] = useState("Why was this tender flagged?");
  const [assistantLoading, setAssistantLoading] = useState(false);
  const [assistantResponse, setAssistantResponse] = useState<any | null>(null);

  const handleAskAssistant = async (tenderId: number, question: string) => {
    try {
      setAssistantLoading(true);
      const res = await askInvestigationAssistant(tenderId, question);
      setAssistantResponse(res);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Assistant query failed");
    } finally {
      setAssistantLoading(false);
    }
  };

  const loadQueue = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchReviewQueue(200, 0); // limit=200, minRisk=0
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

  const handleUpdate = async (data: InvestigationData) => {
    try {
      setUpdating(true);
      await updateTenderReviewStatus(data.tender_id, data.status, data.case_notes, {
        priority: data.priority,
        assigned_to: data.assigned_to,
        evidence_links: data.evidence_links,
        decision_rationale: data.decision_rationale,
      });
      toast.success(`Tender #${data.tender_id} investigation updated: ${data.status}`);
      setSelectedItem(null);
      setCaseNotes("");
      await loadQueue();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Update failed");
      throw e;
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
    // Priority filter
    if (filterPriority !== "ALL" && (item.priority || "medium") !== filterPriority) return false;
    // Overdue SLA filter
    if (overdueOnly && !item.is_overdue) return false;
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
            Prioritized case review workbench for tenders exhibiting Critical and High risk scores, with audit-ledger-sealed statutory status transitions.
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
                    #{t.tender_id} - {(t.tender_title ?? t.title ?? "").slice(0, 32)}... [{score}%]
                  </option>
                );
              })}
            </select>
          </div>

          {/* Min Risk Severity Filter */}
          <div>
            <label className="text-[11px] font-semibold text-surface-600 dark:text-navy-300 block mb-1">
              3. Priority &amp; Severity Filter:
            </label>
            <div className="flex gap-2">
              <select
                value={minRiskThreshold}
                onChange={e => setMinRiskThreshold(Number(e.target.value))}
                className="flex-1 px-2.5 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
              >
                <option value={0}>All Risks (&ge; 0%)</option>
                <option value={50}>High &amp; Crit (&ge; 50%)</option>
                <option value={75}>Critical (&ge; 75%)</option>
              </select>
              <select
                value={filterPriority}
                onChange={e => setFilterPriority(e.target.value)}
                className="flex-1 px-2.5 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
              >
                <option value="ALL">All Priorities</option>
                <option value="critical">Critical Prio</option>
                <option value="high">High Prio</option>
                <option value="medium">Medium Prio</option>
                <option value="low">Low Prio</option>
              </select>
            </div>
            <label className="flex items-center gap-1.5 mt-1.5 text-[11px] text-surface-600 dark:text-navy-300 cursor-pointer">
              <input type="checkbox" checked={overdueOnly} onChange={e => setOverdueOnly(e.target.checked)} className="rounded border-surface-300" />
              Overdue SLA Deadlines Only
            </label>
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
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5 ${filterStatus === id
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
                      className={`px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wide ${item.review_status === "ESCALATED_TO_ACB"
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

                  <div className="flex flex-wrap items-center gap-3 text-xs text-surface-500 dark:text-navy-400">
                    <span>Awardee: <b className="text-surface-700 dark:text-navy-200">{item.winning_vendor}</b></span>
                    <span>•</span>
                    <span className={`px-1.5 py-0.5 rounded font-bold uppercase text-[10px] ${
                      item.priority === "critical" ? "bg-rose-500/15 text-rose-500"
                        : item.priority === "high" ? "bg-amber-500/15 text-amber-500"
                        : "bg-surface-200 dark:bg-navy-800 text-surface-600 dark:text-navy-300"
                    }`}>
                      {item.priority || "medium"} Prio
                    </span>
                    <span>•</span>
                    <span>Assignee: <b>{item.assigned_to || "Unassigned"}</b></span>
                    {item.due_date && (
                      <>
                        <span>•</span>
                        <span className={`font-mono text-[11px] font-semibold ${item.is_overdue ? "text-rose-500" : "text-emerald-600 dark:text-emerald-400"}`}>
                          {item.is_overdue
                            ? `OVERDUE (${Math.abs(item.days_remaining ?? 0)}d)`
                            : `Due ${item.due_date.slice(0, 10)} (${item.days_remaining ?? 0}d left)`}
                        </span>
                      </>
                    )}
                    <span className="italic truncate max-w-xs">{item.reviewer_notes}</span>
                  </div>
                </div>

                <div className="flex items-center gap-3 flex-shrink-0">
                  <RiskBadge level={item.risk_category === "insufficient_data" ? "low" : item.risk_category} score={item.risk_score} />

                  <button
                    onClick={() => {
                      setAssistantItem(item);
                      setAssistantQuestion("Why was this tender flagged?");
                      setAssistantResponse(null);
                      handleAskAssistant(item.tender_id, "Why was this tender flagged?");
                    }}
                    className="px-2.5 py-1.5 rounded-xl text-xs font-semibold bg-surface-200 dark:bg-navy-800 hover:bg-surface-300 dark:hover:bg-navy-700 text-surface-700 dark:text-navy-200 transition-all flex items-center gap-1"
                    title="Open Evidence-Grounded Investigation Assistant"
                  >
                    <Bot size={14} className="text-indigo-500" />
                    Ask Assistant
                  </button>

                  <button
                    onClick={() => { setSelectedItem(item); setCaseNotes(item.reviewer_notes || ""); }}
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

      {/* Enhanced Investigation Workflow Modal */}
      <AnimatePresence>
        {selectedItem && (
          <InvestigationWorkflowModal
            item={selectedItem}
            onClose={() => setSelectedItem(null)}
            onSubmit={handleUpdate}
          />
        )}
      </AnimatePresence>

      {/* Investigation Assistant Drawer/Modal */}
      <AnimatePresence>
        {assistantItem && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
            <motion.div
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.96 }}
              className="w-full max-w-2xl bg-white dark:bg-navy-950 rounded-2xl border border-surface-200 dark:border-navy-800 shadow-2xl overflow-hidden"
            >
              <div className="flex items-center justify-between px-5 py-4 border-b border-surface-200 dark:border-navy-800">
                <div className="flex items-center gap-2">
                  <Bot size={18} className="text-indigo-500" />
                  <div>
                    <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                      Investigation Assistant — {assistantItem.reference_number}
                    </h3>
                    <p className="text-[11px] text-surface-500 dark:text-navy-400">
                      Grounded strictly in persisted database records and verified detector evidence
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setAssistantItem(null)}
                  className="p-1.5 rounded-lg text-surface-400 hover:text-surface-700 dark:hover:text-white"
                >
                  <X size={16} />
                </button>
              </div>

              <div className="p-5 space-y-4 max-h-[75vh] overflow-y-auto">
                <div className="flex flex-wrap gap-2">
                  {[
                    "Why was this tender flagged?",
                    "Show bidder price deviations and BOQ outliers",
                    "Are there vendor relationships or rotation patterns?",
                    "What are the post-award lifecycle risks?",
                  ].map(preset => (
                    <button
                      key={preset}
                      onClick={() => {
                        setAssistantQuestion(preset);
                        handleAskAssistant(assistantItem.tender_id, preset);
                      }}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-medium bg-surface-100 dark:bg-navy-900 hover:bg-indigo-50 dark:hover:bg-indigo-950/40 text-surface-700 dark:text-navy-200 border border-surface-200 dark:border-navy-800"
                    >
                      {preset}
                    </button>
                  ))}
                </div>

                <form
                  onSubmit={e => {
                    e.preventDefault();
                    if (assistantQuestion.trim()) {
                      handleAskAssistant(assistantItem.tender_id, assistantQuestion.trim());
                    }
                  }}
                  className="flex gap-2"
                >
                  <input
                    type="text"
                    value={assistantQuestion}
                    onChange={e => setAssistantQuestion(e.target.value)}
                    placeholder="Ask a specific question about this tender..."
                    className="flex-1 px-3 py-2 rounded-xl text-xs bg-surface-50 dark:bg-navy-900 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white"
                  />
                  <button
                    type="submit"
                    disabled={assistantLoading}
                    className="px-4 py-2 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50 flex items-center gap-1.5"
                  >
                    <Send size={13} />
                    {assistantLoading ? "Analyzing..." : "Ask"}
                  </button>
                </form>

                {assistantLoading ? (
                  <LoadingSpinner message="Retrieving verified DB evidence..." />
                ) : assistantResponse ? (
                  <div className="space-y-3 bg-surface-50 dark:bg-navy-900/60 rounded-xl p-4 border border-surface-200 dark:border-navy-800">
                    <div className="text-xs leading-relaxed whitespace-pre-line text-surface-800 dark:text-navy-100">
                      {assistantResponse.answer}
                    </div>
                    {Array.isArray(assistantResponse.evidence_citations) && assistantResponse.evidence_citations.length > 0 && (
                      <div className="pt-2 border-t border-surface-200 dark:border-navy-800 space-y-1.5">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-surface-500 dark:text-navy-400">
                          Evidence Citations ({assistantResponse.evidence_citations.length})
                        </div>
                        <ul className="space-y-1">
                          {assistantResponse.evidence_citations.map((c: any, idx: number) => (
                            <li key={idx} className="text-[11px] text-surface-600 dark:text-navy-300 flex items-start gap-1.5">
                              <span className="font-mono text-indigo-500 font-bold">[{c.source}]</span>
                              <span>{c.summary}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {assistantResponse.disclaimer && (
                      <p className="text-[10px] italic text-surface-500 dark:text-navy-400 pt-1">
                        {assistantResponse.disclaimer}
                      </p>
                    )}
                  </div>
                ) : null}
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
