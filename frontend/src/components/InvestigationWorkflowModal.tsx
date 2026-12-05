/**
 * InvestigationWorkflowModal — Complete auditor investigation lifecycle
 * 
 * Features:
 * - Case assignment to auditors
 * - Priority levels (Critical, High, Medium, Low)
 * - Investigation notes with timestamps
 * - Evidence attachment links
 * - Decision history timeline
 * - Reviewer feedback system
 * - Full lifecycle: Flag → Assign → Review → Escalate/Dismiss → Record
 */

import { useState } from "react";
import { X, User, AlertTriangle, Clock, FileText, CheckCircle2, XCircle, ArrowRight, Paperclip } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import type { ReviewQueueItem } from "@/types";

interface InvestigationWorkflowModalProps {
  item: ReviewQueueItem;
  onClose: () => void;
  onSubmit: (data: InvestigationData) => Promise<void>;
}

export interface InvestigationData {
  tender_id: number;
  status: string;
  priority: "critical" | "high" | "medium" | "low";
  assigned_to: string;
  case_notes: string;
  evidence_links: string[];
  reviewer_feedback?: string;
  decision_rationale: string;
}

const STATUS_OPTIONS = [
  { value: "FLAGGED_FOR_AUDIT", label: "Flagged for Audit", icon: <AlertTriangle size={14} />, color: "text-amber-500" },
  { value: "UNDER_INVESTIGATION", label: "Under Investigation", icon: <Clock size={14} />, color: "text-blue-500" },
  { value: "CLEARED", label: "Cleared (No Anomaly)", icon: <CheckCircle2 size={14} />, color: "text-emerald-500" },
  { value: "DISMISSED", label: "Dismissed", icon: <XCircle size={14} />, color: "text-slate-500" },
  { value: "ESCALATED_TO_ACB", label: "Escalated for Review", icon: <ArrowRight size={14} />, color: "text-red-500" },
];

const PRIORITY_OPTIONS = [
  { value: "critical" as const, label: "Critical", color: "bg-red-500/20 text-red-600 border-red-500/30" },
  { value: "high" as const, label: "High", color: "bg-orange-500/20 text-orange-600 border-orange-500/30" },
  { value: "medium" as const, label: "Medium", color: "bg-amber-500/20 text-amber-600 border-amber-500/30" },
  { value: "low" as const, label: "Low", color: "bg-blue-500/20 text-blue-600 border-blue-500/30" },
];

export default function InvestigationWorkflowModal({ item, onClose, onSubmit }: InvestigationWorkflowModalProps) {
  const [status, setStatus] = useState<string>(item.review_status || "FLAGGED_FOR_AUDIT");
  const [priority, setPriority] = useState<"critical" | "high" | "medium" | "low">(
    item.priority ||
    (item.risk_category === "critical" ? "critical" :
     item.risk_category === "high" ? "high" : "medium")
  );
  const [assignedTo, setAssignedTo] = useState<string>(item.assigned_to || "Lead Investigator");
  const [caseNotes, setCaseNotes] = useState<string>("");
  const [evidenceLinks, setEvidenceLinks] = useState<string[]>(item.evidence_links || []);
  const [newEvidenceLink, setNewEvidenceLink] = useState<string>("");
  const [reviewerFeedback, setReviewerFeedback] = useState<string>("");
  const [decisionRationale, setDecisionRationale] = useState<string>(item.decision_rationale || "");
  const [submitting, setSubmitting] = useState(false);

  const addEvidenceLink = () => {
    if (newEvidenceLink.trim()) {
      setEvidenceLinks([...evidenceLinks, newEvidenceLink.trim()]);
      setNewEvidenceLink("");
    }
  };

  const removeEvidenceLink = (index: number) => {
    setEvidenceLinks(evidenceLinks.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    try {
      setSubmitting(true);
      await onSubmit({
        tender_id: item.tender_id,
        status,
        priority,
        assigned_to: assignedTo,
        case_notes: caseNotes,
        evidence_links: evidenceLinks,
        reviewer_feedback: reviewerFeedback || undefined,
        decision_rationale: decisionRationale,
      });
      onClose();
    } catch (error) {
      console.error("Failed to submit investigation:", error);
    } finally {
      setSubmitting(false);
    }
  };

  const currentStatusOption = STATUS_OPTIONS.find(opt => opt.value === status);

  return (
    <div 
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm overflow-y-auto"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.95, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.95, opacity: 0 }}
        className="bg-white dark:bg-navy-900 rounded-2xl shadow-2xl max-w-3xl w-full border border-surface-200 dark:border-navy-700 my-8"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="p-6 border-b border-surface-200 dark:border-navy-700">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-lg font-bold text-surface-900 dark:text-white flex items-center gap-2">
                <FileText size={20} className="text-indigo-500" />
                Investigation Workflow — Tender #{item.tender_id}
              </h2>
              <p className="text-sm text-surface-500 dark:text-navy-400 mt-1">
                {item.tender_title || "Untitled Tender"}
              </p>
              <p className="text-xs text-surface-400 dark:text-navy-500 mt-0.5">
                Department: {item.department || "N/A"} | Current Risk: {item.risk_category?.toUpperCase() || "UNKNOWN"}
              </p>
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Form Content */}
        <form onSubmit={handleSubmit} className="p-6 space-y-6">
          {/* Case Assignment & Priority */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
                <User size={14} className="inline mr-1" />
                Assign to Auditor
              </label>
              <select
                value={assignedTo}
                onChange={(e) => setAssignedTo(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-50 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white text-sm"
                required
              >
                <option value="Chief Auditor">Chief Auditor</option>
                <option value="Senior Investigator - Dept A">Senior Investigator - Dept A</option>
                <option value="Senior Investigator - Dept B">Senior Investigator - Dept B</option>
                <option value="Forensic Analyst">Forensic Analyst</option>
                <option value="Compliance Officer">Compliance Officer</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
                <AlertTriangle size={14} className="inline mr-1" />
                Priority Level
              </label>
              <div className="flex gap-2">
                {PRIORITY_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setPriority(opt.value)}
                    className={`flex-1 px-3 py-2 rounded-lg text-xs font-bold border-2 transition-all ${
                      priority === opt.value
                        ? opt.color
                        : "bg-surface-50 dark:bg-navy-800 border-surface-200 dark:border-navy-700 text-surface-600 dark:text-navy-400"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Status Selection */}
          <div>
            <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
              Investigation Status
            </label>
            <div className="grid grid-cols-2 gap-2">
              {STATUS_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setStatus(opt.value)}
                  className={`p-3 rounded-lg border-2 transition-all text-left ${
                    status === opt.value
                      ? "bg-indigo-50 dark:bg-indigo-950/20 border-indigo-500/50"
                      : "bg-surface-50 dark:bg-navy-800 border-surface-200 dark:border-navy-700"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className={opt.color}>{opt.icon}</span>
                    <span className={`text-sm font-semibold ${status === opt.value ? "text-indigo-600 dark:text-indigo-400" : "text-surface-700 dark:text-navy-300"}`}>
                      {opt.label}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </div>

          {/* Investigation Notes */}
          <div>
            <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
              Investigation Notes
              <span className="text-xs font-normal text-surface-500 dark:text-navy-400 ml-2">
                (Timestamped & committed to audit ledger)
              </span>
            </label>
            <textarea
              value={caseNotes}
              onChange={(e) => setCaseNotes(e.target.value)}
              placeholder="Document investigation findings, evidence reviewed, interviews conducted, data analysis results..."
              rows={4}
              className="w-full px-3 py-2 rounded-lg bg-surface-50 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white text-sm resize-none"
              required
            />
          </div>

          {/* Evidence Attachments */}
          <div>
            <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
              <Paperclip size={14} className="inline mr-1" />
              Evidence Attachments & Links
            </label>
            <div className="space-y-2">
              {evidenceLinks.map((link, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-2 p-2 rounded-lg bg-surface-50 dark:bg-navy-800 border border-surface-200 dark:border-navy-700"
                >
                  <Paperclip size={14} className="text-indigo-500 flex-shrink-0" />
                  <span className="text-xs text-surface-700 dark:text-navy-300 flex-1 truncate">
                    {link}
                  </span>
                  <button
                    type="button"
                    onClick={() => removeEvidenceLink(idx)}
                    className="p-1 rounded hover:bg-surface-200 dark:hover:bg-navy-700 text-red-500"
                  >
                    <XCircle size={14} />
                  </button>
                </div>
              ))}
              <div className="flex gap-2">
                <input
                  type="text"
                  value={newEvidenceLink}
                  onChange={(e) => setNewEvidenceLink(e.target.value)}
                  placeholder="https://evidence-link.com/document.pdf or /tenders/123"
                  className="flex-1 px-3 py-2 rounded-lg bg-surface-50 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white text-sm"
                  onKeyPress={(e) => e.key === "Enter" && (e.preventDefault(), addEvidenceLink())}
                />
                <button
                  type="button"
                  onClick={addEvidenceLink}
                  className="px-4 py-2 rounded-lg bg-indigo-500 hover:bg-indigo-600 text-white text-sm font-semibold"
                >
                  Add
                </button>
              </div>
            </div>
          </div>

          {/* Decision Rationale */}
          <div>
            <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
              Decision Rationale
              <span className="text-xs font-normal text-surface-500 dark:text-navy-400 ml-2">
                (Explain why this status was chosen)
              </span>
            </label>
            <textarea
              value={decisionRationale}
              onChange={(e) => setDecisionRationale(e.target.value)}
              placeholder="Provide statutory justification, risk assessment summary, or clearance reasoning..."
              rows={3}
              className="w-full px-3 py-2 rounded-lg bg-surface-50 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white text-sm resize-none"
              required
            />
          </div>

          {/* Reviewer Feedback (Optional) */}
          {status === "CLEARED" || status === "ESCALATED_TO_ACB" ? (
            <div>
              <label className="block text-sm font-bold text-surface-700 dark:text-navy-300 mb-2">
                Reviewer Feedback
                <span className="text-xs font-normal text-surface-500 dark:text-navy-400 ml-2">
                  (Optional - for supervisor review)
                </span>
              </label>
              <textarea
                value={reviewerFeedback}
                onChange={(e) => setReviewerFeedback(e.target.value)}
                placeholder="Supervisor comments, quality assurance notes, or additional recommendations..."
                rows={2}
                className="w-full px-3 py-2 rounded-lg bg-surface-50 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white text-sm resize-none"
              />
            </div>
          ) : null}

          {/* Action Buttons */}
          <div className="flex items-center justify-between pt-4 border-t border-surface-200 dark:border-navy-700">
            <p className="text-xs text-surface-500 dark:text-navy-400">
              Decision will be timestamped and recorded in tamper-evident audit ledger
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-lg bg-surface-200 dark:bg-navy-800 text-surface-700 dark:text-navy-300 font-semibold text-sm hover:bg-surface-300 dark:hover:bg-navy-700 transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {submitting ? (
                  <>
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                    >
                      <Clock size={14} />
                    </motion.div>
                    Committing...
                  </>
                ) : (
                  <>
                    <CheckCircle2 size={14} />
                    Commit to Ledger
                  </>
                )}
              </button>
            </div>
          </div>
        </form>
      </motion.div>
    </div>
  );
}
