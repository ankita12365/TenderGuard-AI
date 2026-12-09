import { useState, useEffect, useRef, useMemo } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowLeft, RefreshCw, Play, Send, MessageSquare,
  ExternalLink, FileText, FileDown, Scale, Sliders, CheckCircle2, Sparkles, Filter, AlertTriangle,
  Clock, List
} from "lucide-react";
import toast from "react-hot-toast";
import {
  fetchTender, fetchTenderRisk, scoreTender, buildLocalExplanation,
  fetchNotes, appendNote, fetchTenderCounterfactual, simulateWhatIfRecalculation,
  downloadTenderPdfReport, fetchTenders, fetchTenderDocumentSimilarity,
  fetchTenderBoqAnalysis, fetchTenderLifecycle, askInvestigationAssistant,
  fetchTenderEvidenceTimeline
} from "@/services/api";
import type {
  TenderRead, RiskAssessment, ExplanationResult, RiskCategory, NoteEntry,
  CounterfactualResponse, WhatIfRecalculation, TenderListItem
} from "@/types";
import RiskBadge from "@/components/RiskBadge";
import RiskGauge from "@/components/RiskGauge";
import FactorBreakdownCard from "@/components/FactorBreakdownCard";
import DetectedEvidenceCard from "@/components/DetectedEvidenceCard";
import ErrorBanner from "@/components/ErrorBanner";
import EmptyState from "@/components/EmptyState";
import SkeletonLoader from "@/components/SkeletonLoader";
import SimilarCases from "@/components/SimilarCases";
import HowItWorks, { type WorkedExample } from "@/components/HowItWorks";
import Tabs, { type Tab } from "@/components/Tabs";
import EvidenceTimeline, { type TimelineEvent } from "@/components/investigation/EvidenceTimeline";
import BOQAnalysis, { type BOQAnalysisData } from "@/components/investigation/BOQAnalysis";
import { fadeUp } from "@/lib/motion";

function riskFromScore(s?: number): RiskCategory {
  const v = (s ?? 0) * 100;
  if (v >= 76) return "critical";
  if (v >= 51) return "high";
  if (v >= 26) return "medium";
  return "low";
}

const CAT_LABELS: Record<string, string> = {
  construction: "Construction", it_services: "IT Services", consulting: "Consulting",
  supplies: "Supplies", healthcare: "Healthcare", infrastructure: "Infrastructure",
  education: "Education", defence: "Defence", other: "Other",
};

const STATUS_CHIP: Record<string, string> = {
  open: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/40",
  awarded: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800/40",
  closed: "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200 dark:border-amber-800/40",
  cancelled: "bg-surface-100 text-surface-500 dark:bg-navy-800 dark:text-navy-400 border border-surface-200 dark:border-navy-700",
};

// ── Static "How it works" examples ────────────────────────────────────────────

const PRICE_EXAMPLE: WorkedExample = {
  title: "Price Anomaly Detector",
  mechanism: "Isolation Forest scores each bid amount relative to the population of all bids in the same tender category. Negative decision values indicate outliers.",
  formula: "sub_score = clip(−decision_value / 0.5 × 100, 0, 100)",
  example: "Category: Construction · median bid ≈ USD 4.2M · this bid: USD 690K (6.1× below median) → IsolationForest decision: −0.31 → score 62/100.",
};
const WINNER_EXAMPLE: WorkedExample = {
  title: "Repeated Winner Detector",
  mechanism: "Computes the winning vendor's win rate within the same department over the last 50 awarded tenders. Score = win_rate^0.6 × 100.",
  formula: "sub_score = min(win_rate ^ 0.6 × 100, 100)",
  example: "Vendor won 9 of 14 Ministry of Infrastructure tenders (64%) → score 83/100.",
};
const RELATION_EXAMPLE: WorkedExample = {
  title: "Vendor Relationship Detector",
  mechanism: "Checks every bidder pair against VendorRelationship records. Each connected pair adds confidence × type_weight to the score (capped at 100).",
  formula: "sub_score = min(Σ confidence × weight, 100)  · weights: bank=35, director=30, address=25, cobid=20",
  example: "Vendors A and B share director 'R. Mehta' (conf 0.9 → 27 pts) and address (conf 0.85 → 21 pts) → score 48/100.",
};
const ROTATION_EXAMPLE: WorkedExample = {
  title: "Bid Rotation Detector",
  mechanism: "Analyzes the historical sequence of winners among the current bidders for predictable patterns. Uses Markov chains and cyclical detection.",
  formula: "sub_score = (markov_entropy_drop × 0.4 + cycle_predictability × 0.6) × 100",
  example: "Bidders A, B, C have won in sequence A→B→C→A→B. The sequence has zero entropy (highly predictable) → score 95/100.",
};
const COVER_EXAMPLE: WorkedExample = {
  title: "Cover Bidding Detector",
  mechanism: "Detects losing bids that are clustered just slightly above the winning bid, creating a false impression of competition.",
  formula: "sub_score = (1 - (margin_above_winner - 0.004) / (0.06 - 0.004)) × 100",
  example: "Winner bid 1M. Losers bid 1.01M (+1%) and 1.02M (+2%). Margin is very tight (within 0.4%–6% threshold) → score 88/100.",
};
const COMPLEMENTARY_EXAMPLE: WorkedExample = {
  title: "Complementary Bidding Detector",
  mechanism: "Identifies structurally identical bid documents or extremely tight line-item variance across different bidders, indicating shared preparation.",
  formula: "sub_score = max(0, 100 - (line_item_variance_cv × 1000))",
  example: "Vendors submitted bids with line items varying by less than 0.1% coefficient of variation (CV) → score 92/100.",
};

// ── Case notes component ──────────────────────────────────────────────────────

function CaseNotes({ tenderId }: { tenderId: number }) {
  const [notes, setNotes] = useState<NoteEntry[]>([]);
  const [text, setText] = useState("");
  const [posting, setPosting] = useState(false);
  const [loading, setLoading] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchNotes(tenderId)
      .then(setNotes)
      .catch(() => setNotes([]))
      .finally(() => setLoading(false));
  }, [tenderId]);

  const submit = async () => {
    if (!text.trim()) return;
    setPosting(true);
    try {
      await appendNote(tenderId, text.trim(), "auditor");
      const updated = await fetchNotes(tenderId);
      setNotes(updated);
      setText("");
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 100);
      toast.success("Audit note recorded.");
    } catch { toast.error("Failed to save case note."); }
    finally { setPosting(false); }
  };

  if (loading) return <div className="h-14 skeleton rounded-2xl" />;

  return (
    <div className="card-elevated space-y-4 backdrop-blur-md">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded-lg bg-indigo-500/10 text-indigo-500">
            <MessageSquare size={14} />
          </div>
          <h3 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-widest">
            Auditor Case Notes
          </h3>
        </div>
        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-surface-100 dark:bg-navy-800 text-surface-500 dark:text-navy-400 font-data">
          {notes.length} note{notes.length !== 1 ? "s" : ""}
        </span>
      </div>

      {/* Thread */}
      <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
        {notes.length === 0 ? (
          <p className="text-xs text-surface-400 text-center py-4 italic">
            No audit notes on record. Record observations or investigation actions below.
          </p>
        ) : (
          <AnimatePresence initial={false}>
            {notes.map((n, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2 }}
                className="rounded-xl bg-surface-50/80 dark:bg-navy-800/60 border border-surface-100 dark:border-navy-700/60 p-3"
              >
                <p className="text-xs text-surface-800 dark:text-navy-100 leading-relaxed font-medium">{n.text}</p>
                <p className="text-[10px] text-surface-400 dark:text-navy-400 mt-1.5 font-data flex items-center gap-2">
                  <span className="font-bold text-indigo-600 dark:text-indigo-400">@{n.author}</span>
                  &middot;
                  <span>{new Date(n.created_at).toLocaleString("en-GB", {
                    day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
                  })}</span>
                </p>
              </motion.div>
            ))}
          </AnimatePresence>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="flex gap-2">
        <input
          value={text}
          onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
          placeholder="Type observation note and press Enter…"
          className="input flex-1 text-xs py-2 rounded-xl"
        />
        <motion.button
          whileTap={{ scale: 0.93 }}
          onClick={submit}
          disabled={!text.trim() || posting}
          className="btn-primary text-xs px-3.5 py-2 disabled:opacity-50 flex items-center justify-center rounded-xl shadow-glow-indigo"
        >
          {posting ? (
            <span className="inline-block w-3.5 h-3.5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
          ) : (
            <Send size={13} />
          )}
        </motion.button>
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function TenderDetail() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const tenderId = parseInt(id ?? "0");

  const [allTenders, setAllTenders] = useState<TenderListItem[]>([]);
  const [selectedDept, setSelectedDept] = useState<string>("ALL");

  const [tender, setTender] = useState<TenderRead | null>(null);
  const [ra, setRa] = useState<RiskAssessment | null>(null);
  const [explain, setExplain] = useState<ExplanationResult | null>(null);
  const [cf, setCf] = useState<CounterfactualResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [scoring, setScoring] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Load tender list for the dropdown selector
  useEffect(() => {
    fetchTenders(0, 100)
      .then(res => setAllTenders(res))
      .catch(() => { });
  }, []);

  // Unique departments from loaded tenders
  const departments = useMemo(() => {
    const set = new Set<string>();
    allTenders.forEach(t => {
      if (t.department) set.add(t.department);
    });
    return Array.from(set).sort();
  }, [allTenders]);

  // Filtered tenders for selected department
  const deptTenders = useMemo(() => {
    if (selectedDept === "ALL") return allTenders;
    return allTenders.filter(t => t.department === selectedDept);
  }, [allTenders, selectedDept]);

  // What-If workbench states
  const [whatIfBidders, setWhatIfBidders] = useState(1);
  const [whatIfDisqualify, setWhatIfDisqualify] = useState(true);
  const [whatIfDays, setWhatIfDays] = useState(14);
  const [whatIfRecalc, setWhatIfRecalc] = useState<WhatIfRecalculation | null>(null);
  const [recalculating, setRecalculating] = useState(false);
  const [docSim, setDocSim] = useState<{ matches: any[]; near_duplicates_count: number } | null>(null);
  const [boqAnalysis, setBoqAnalysis] = useState<any | null>(null);
  const [lifecycle, setLifecycle] = useState<any | null>(null);
  const [timelineEvents, setTimelineEvents] = useState<TimelineEvent[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [assistantQ, setAssistantQ] = useState("Why was this tender flagged?");
  const [assistantResp, setAssistantResp] = useState<any | null>(null);
  const [askingAssistant, setAskingAssistant] = useState(false);

  const askAssistant = async (qText?: string) => {
    const q = (qText ?? assistantQ).trim();
    if (!q) return;
    setAssistantQ(q);
    setAskingAssistant(true);
    try {
      const res = await askInvestigationAssistant(tenderId, q);
      setAssistantResp(res);
    } catch {
      toast.error("Failed to query Investigation Assistant.");
    } finally {
      setAskingAssistant(false);
    }
  };

  const loadData = () => {
    setLoading(true); setError(null);
    fetchTender(tenderId)
      .then(t => {
        setTender(t);
        if (t.department && selectedDept === "ALL") {
          setSelectedDept(t.department);
        }
        fetchTenderRisk(tenderId)
          .then(r => {
            setRa(r);
            const serverExplain = (r as any).explanation as ExplanationResult | undefined;
            setExplain(serverExplain ?? buildLocalExplanation(r));
          })
          .catch(() => { });
        fetchTenderCounterfactual(tenderId)
          .then(setCf)
          .catch(() => { });
        fetchTenderDocumentSimilarity(tenderId)
          .then(setDocSim)
          .catch(() => { });
        fetchTenderBoqAnalysis(tenderId)
          .then(setBoqAnalysis)
          .catch(() => { });
        fetchTenderLifecycle(tenderId)
          .then(setLifecycle)
          .catch(() => { });
        
        // Load evidence timeline
        setTimelineLoading(true);
        fetchTenderEvidenceTimeline(tenderId)
          .then(res => setTimelineEvents(res.events || []))
          .catch(() => setTimelineEvents([]))
          .finally(() => setTimelineLoading(false));
        
        askInvestigationAssistant(tenderId, "Why was this tender flagged?")
          .then(setAssistantResp)
          .catch(() => { });
      })
      .catch(e => setError(e instanceof Error ? e.message : "Failed to load tender."))
      .finally(() => setLoading(false));
  };

  useEffect(loadData, [tenderId]);

  const handleScore = () => {
    setScoring(true);
    scoreTender(tenderId)
      .then(r => {
        setRa(r);
        const serverExplain = (r as any).explanation as ExplanationResult | undefined;
        setExplain(serverExplain ?? buildLocalExplanation(r));
        fetchTenderCounterfactual(tenderId).then(setCf).catch(() => { });
        toast.success("Risk assessment completed.");
      })
      .catch(e => toast.error(e instanceof Error ? e.message : "Scoring failed."))
      .finally(() => setScoring(false));
  };

  const handleDownloadPdf = async () => {
    try {
      setDownloadingPdf(true);
      await downloadTenderPdfReport(tenderId);
      toast.success("Forensic PDF Dossier downloaded successfully.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to compile PDF dossier.");
    } finally {
      setDownloadingPdf(false);
    }
  };

  const handleSimulateWhatIf = async () => {
    try {
      setRecalculating(true);
      const baseScores = (ra?.explanation_json?.sub_scores as Record<string, number>) ?? {
        price_anomaly: 30,
        bid_rotation: 20,
        cover_bidding: 25,
        vendor_relation: 25,
        repeated_winner: 15,
      };
      const adjustments = {
        add_independent_bidders: whatIfBidders,
        remove_conflicted_vendors: whatIfDisqualify,
        extend_notice_days: whatIfDays,
      };
      const res = await simulateWhatIfRecalculation(baseScores, adjustments);
      setWhatIfRecalc(res);
      toast.success("What-If simulation recalculated.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Simulation failed.");
    } finally {
      setRecalculating(false);
    }
  };

  if (loading) return <SkeletonLoader preset="detail" />;
  if (!tender) return <ErrorBanner message={error ?? "Tender not found."} />;

  const risk = riskFromScore(ra?.risk_score ?? tender.risk_score);
  const raScore = ra?.risk_score ?? tender.risk_score;
  const composite = (raScore ?? 0) * 100;

  return (
    <div className="space-y-6 relative">
      {/* Floating ambient gradients */}
      <div className="absolute -top-10 -left-10 w-96 h-96 bg-indigo-500/10 dark:bg-indigo-500/15 rounded-full blur-3xl pointer-events-none animate-blob" />
      <div className="absolute top-48 -right-10 w-80 h-80 bg-purple-500/10 dark:bg-violet-500/15 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-2000" />

      {/* Breadcrumb */}
      <Link
        to="/tenders"
        className="inline-flex items-center gap-1.5 text-sm text-surface-500 dark:text-navy-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors font-medium relative z-10"
      >
        <ArrowLeft size={15} /> Back to Tenders Registry
      </Link>

      {/* Contract & Department Quick Selector Bar */}
      <div className="bg-surface-100/70 dark:bg-navy-900/60 backdrop-blur-md p-4 rounded-2xl border border-surface-200 dark:border-navy-800 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4 relative z-10">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-indigo-500/10 text-indigo-500 flex items-center justify-center">
            <Filter size={16} />
          </div>
          <div>
            <span className="text-xs font-bold text-surface-900 dark:text-white block">
              Audit Contract Navigator (Quick Switch):
            </span>
            <span className="text-[11px] text-surface-500 dark:text-navy-400 block">
              1st Select Department → 2nd Select Tender Contract to evaluate
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Department Dropdown */}
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">Dept:</span>
            <select
              value={selectedDept}
              onChange={e => setSelectedDept(e.target.value)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Departments ({departments.length})</option>
              {departments.map(d => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          {/* Tender Selector */}
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">Contract:</span>
            <select
              value={tenderId}
              onChange={e => navigate(`/tenders/${e.target.value}`)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold max-w-xs"
            >
              {deptTenders.map(t => (
                <option key={t.id} value={t.id}>
                  #{t.id} - {t.title.slice(0, 32)}...
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Header Banner */}
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        className="card-elevated p-6 relative z-10 backdrop-blur-md flex flex-col sm:flex-row sm:items-start justify-between gap-5"
      >
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2.5 flex-wrap mb-2.5">
            <RiskBadge level={risk} score={raScore} size="lg" showScore />
            {tender.category && (
              <span className="text-xs bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800/40 px-2.5 py-1 rounded-full font-semibold">
                {CAT_LABELS[tender.category] ?? tender.category}
              </span>
            )}
            <span className={`text-xs font-bold px-2.5 py-1 rounded-full ${STATUS_CHIP[tender.status] ?? STATUS_CHIP.closed}`}>
              {tender.status.charAt(0).toUpperCase() + tender.status.slice(1)}
            </span>
          </div>
          <h1 className="page-title leading-snug">{tender.title}</h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-1 flex items-center gap-2">
            <span>{tender.department ?? "Unassigned Department"}</span>
            &middot;
            <span className="font-data font-semibold">Ref #{tender.id}</span>
          </p>
        </div>

        <div className="flex gap-2.5 flex-shrink-0 self-start sm:self-auto flex-wrap">
          <motion.button
            whileTap={{ scale: 0.95 }}
            onClick={handleDownloadPdf}
            disabled={downloadingPdf}
            className="btn-secondary text-xs px-3.5 py-2 flex items-center gap-1.5 rounded-xl border-indigo-200 dark:border-indigo-800 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-950/40"
          >
            <FileDown size={14} className={downloadingPdf ? "animate-bounce" : ""} />
            {downloadingPdf ? "Compiling Dossier…" : "Forensic PDF Dossier"}
          </motion.button>

          {ra ? (
            <motion.button
              whileTap={{ scale: 0.95 }}
              onClick={handleScore}
              disabled={scoring}
              className="btn-secondary text-xs px-4 py-2 flex items-center gap-1.5 rounded-xl"
            >
              <RefreshCw size={13} className={scoring ? "animate-spin" : ""} />
              {scoring ? "Auditing Models…" : "Re-Score Assessment"}
            </motion.button>
          ) : (
            <motion.button
              whileTap={{ scale: 0.95 }}
              onClick={handleScore}
              disabled={scoring}
              className="btn-primary px-4 py-2 flex items-center gap-2 rounded-xl shadow-glow-indigo"
            >
              {scoring ? (
                <>
                  <span className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                  Running AI Models…
                </>
              ) : (
                <>
                  <Play size={14} /> Run Fraud Risk Score
                </>
              )}
            </motion.button>
          )}
        </div>
      </motion.div>

      {/* 3-column Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 relative z-10">
        {/* Left 2 columns */}
        <div className="lg:col-span-2 space-y-6">
          {/* Tender details */}
          <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated backdrop-blur-md">
            <h2 className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-widest mb-4">
              Procurement Specifications
            </h2>
            <dl className="grid grid-cols-2 sm:grid-cols-3 gap-x-6 gap-y-4">
              {[
                { label: "Estimated Value", val: tender.estimated_value != null ? `${tender.currency} ${tender.estimated_value.toLocaleString()}` : "—", mono: true },
                { label: "Department", val: tender.department ?? "—" },
                { label: "Procurement Type", val: tender.category ? (CAT_LABELS[tender.category] ?? tender.category) : "—" },
                { label: "Notice Published", val: tender.published_date ? new Date(tender.published_date).toLocaleDateString("en-GB") : "—", mono: true },
                { label: "Submission Deadline", val: tender.deadline ? new Date(tender.deadline).toLocaleDateString("en-GB") : "—", mono: true },
                { label: "Current Status", val: tender.status.charAt(0).toUpperCase() + tender.status.slice(1) },
              ].map(item => (
                <div key={item.label} className="p-3 rounded-xl bg-surface-50/80 dark:bg-navy-800/40 border border-surface-100 dark:border-navy-700/60">
                  <dt className="text-[10px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-wider">{item.label}</dt>
                  <dd className={`mt-1 text-sm font-semibold text-surface-800 dark:text-navy-100 ${item.mono ? "font-data" : ""}`}>
                    {item.val}
                  </dd>
                </div>
              ))}
            </dl>

            {tender.description && (
              <div className="mt-4 pt-4 border-t border-surface-100 dark:border-navy-700/60">
                <p className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-wide mb-1.5">Project Scope Summary</p>
                <p className="text-sm text-surface-600 dark:text-navy-300 leading-relaxed">{tender.description}</p>
              </div>
            )}

            {/* NLP Entities */}
            {tender.nlp_result && (() => {
              const nlp = tender.nlp_result;
              const rows = [
                ["Vendors Mentioned", nlp.vendor_names],
                ["Financial Amounts", nlp.amounts],
                ["Deadlines / Dates", nlp.dates],
                ["Agency Units", nlp.departments],
              ].filter(([, v]) => (v as string[]).length > 0);

              return rows.length > 0 ? (
                <div className="mt-4 pt-4 border-t border-surface-100 dark:border-navy-700/60">
                  <p className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-wide mb-3">
                    NLP Extracted Contract Entities
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {rows.map(([label, items]) => (
                      <div key={label as string} className="p-2.5 rounded-xl bg-surface-50/60 dark:bg-navy-800/30 border border-surface-100 dark:border-navy-700/40">
                        <p className="text-[10px] text-surface-400 font-bold uppercase mb-1.5">{label}</p>
                        <div className="flex flex-wrap gap-1.5">
                          {(items as string[]).map(v => (
                            <span key={v} className="text-[11px] bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 px-2 py-0.5 rounded-md font-semibold border border-indigo-200/50 dark:border-indigo-800/40">
                              {v}
                            </span>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null;
            })()}
          </motion.div>

          {/* Risk assessment breakdown */}
          {explain ? (
            <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated backdrop-blur-md space-y-5">
              {(ra as any)?.data_completeness?.insufficient_data && (
                <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-700 dark:text-amber-300">
                  <strong>Insufficient Data (Not Low Risk):</strong> Completeness {(ra as any).data_completeness.completeness_pct}% ({(ra as any).data_completeness.bid_count} bid(s)). Statistical predictions are withheld until at least 2 bids and core tender metadata are available.
                </div>
              )}

              {(ra?.explanation_json as any)?.risk_dimensions && (
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
                  <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                    <p className="text-[10px] text-surface-500 uppercase font-semibold">ML Risk</p>
                    <p className="text-base font-bold font-mono text-indigo-500 mt-0.5">
                      {(ra?.explanation_json as any).risk_dimensions.ml_risk?.available
                        ? `${Number((ra?.explanation_json as any).risk_dimensions.ml_risk.score).toFixed(1)}`
                        : "Unavailable"}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                    <p className="text-[10px] text-surface-500 uppercase font-semibold">Statistical Risk</p>
                    <p className="text-base font-bold font-mono text-surface-900 dark:text-white mt-0.5">
                      {(ra?.explanation_json as any).risk_dimensions.statistical_risk?.available
                        ? `${Number((ra?.explanation_json as any).risk_dimensions.statistical_risk.score).toFixed(1)}`
                        : "Unavailable"}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                    <p className="text-[10px] text-surface-500 uppercase font-semibold">Graph Risk</p>
                    <p className="text-base font-bold font-mono text-purple-500 mt-0.5">
                      {(ra?.explanation_json as any).risk_dimensions.graph_risk?.available
                        ? `${Number((ra?.explanation_json as any).risk_dimensions.graph_risk.score).toFixed(1)}`
                        : "Unavailable"}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                    <p className="text-[10px] text-surface-500 uppercase font-semibold">Data Availability</p>
                    <p className="text-base font-bold font-mono text-surface-900 dark:text-white mt-0.5">
                      {(ra?.explanation_json as any).risk_dimensions.data_availability?.completeness_pct ?? 0}%
                    </p>
                    <p className="text-[10px] text-surface-400">
                      {(ra?.explanation_json as any).risk_dimensions.data_availability?.available_detectors ?? 0}/{(ra?.explanation_json as any).risk_dimensions.data_availability?.total_detectors ?? 7} detectors
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                    <p className="text-[10px] text-surface-500 uppercase font-semibold">Final Risk</p>
                    <p className="text-base font-bold font-mono text-surface-900 dark:text-white mt-0.5">
                      {(ra?.explanation_json as any).risk_dimensions.final_risk?.reliable
                        ? `${Number((ra?.explanation_json as any).risk_dimensions.final_risk.score).toFixed(1)}`
                        : "Insufficient"}
                    </p>
                    <p className="text-[10px] uppercase text-surface-400">
                      {String((ra?.explanation_json as any).risk_dimensions.final_risk?.category ?? "unknown").replace(/_/g, " ")}
                    </p>
                  </div>
                </div>
              )}

              {Array.isArray((ra?.explanation_json as any)?.investigation_alerts) &&
                (ra?.explanation_json as any).investigation_alerts.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-[10px] font-bold text-red-500 uppercase tracking-widest">
                      Independent Evidence-Based Investigation Alerts
                    </p>
                    <div className="space-y-2">
                      {(ra?.explanation_json as any).investigation_alerts.map((al: any) => (
                        <div key={al.alert_id} className="p-3 rounded-xl bg-red-500/10 border border-red-500/25 text-xs space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-surface-900 dark:text-white">{al.title}</span>
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-red-500/20 text-red-600 dark:text-red-300">
                              {al.severity}
                            </span>
                          </div>
                          <p className="text-surface-600 dark:text-navy-300">{al.evidence}</p>
                          <p className="text-[11px] text-indigo-600 dark:text-indigo-300">Action: {al.recommended_action}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

              <div>
                <h2 className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-widest mb-4">
                  Machine Learning Anomaly Attribution
                </h2>
                <FactorBreakdownCard explanation={explain} />
              </div>

              {(ra?.explanation_json as any)?.shap_local?.available && (
                <div className="pt-4 border-t border-surface-100 dark:border-navy-700/60 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-[10px] font-bold text-surface-400 uppercase tracking-widest">
                      Base ML Model TreeSHAP Log-Odds ({(ra?.explanation_json as any).shap_local.method})
                    </p>
                    {(ra?.explanation_json as any)?.ml_model_score !== undefined && (
                      <span className="text-[11px] font-mono text-indigo-500">
                        ML Score: {Number((ra?.explanation_json as any).ml_model_score).toFixed(1)} · Hybrid Final: {Number((ra?.explanation_json as any).composite_score ?? ra?.risk_score ?? 0).toFixed(1)}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-surface-500 dark:text-navy-400">
                    TreeSHAP explains the calibrated XGBoost award-level model only; the final hybrid risk score also incorporates observed co-bidding, corporate relationship, and rigging detectors.
                  </p>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                    {Object.entries((ra?.explanation_json as any).shap_local.contributions || {}).map(([feat, phi]) => {
                      const val = Number(phi);
                      return (
                        <div key={feat} className="p-2 rounded-lg bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                          <p className="text-[10px] text-surface-500 truncate">{feat}</p>
                          <p className={`font-mono font-bold ${val > 0 ? "text-red-500" : "text-emerald-500"}`}>
                            {val > 0 ? "+" : ""}{val.toFixed(3)}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {docSim && docSim.matches && docSim.matches.length > 0 && (
                <div className="pt-4 border-t border-surface-100 dark:border-navy-700/60 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-[10px] font-bold text-surface-400 uppercase tracking-widest">
                      Document Similarity &amp; Near-Duplicate Detection (TF-IDF Cosine)
                    </p>
                    {docSim.near_duplicates_count > 0 && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-500">
                        {docSim.near_duplicates_count} Near-Duplicate (&ge; 0.85)
                      </span>
                    )}
                  </div>
                  <div className="space-y-1.5 text-xs">
                    {docSim.matches.map((m: any) => (
                      <Link
                        key={m.tender_id}
                        to={`/tenders/${m.tender_id}`}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 hover:border-indigo-400 transition-colors"
                      >
                        <div className="min-w-0">
                          <p className="font-semibold truncate text-surface-900 dark:text-white">{m.title}</p>
                          <p className="text-[11px] text-surface-500 truncate">{m.department || "Unspecified"} · {m.category}</p>
                        </div>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          {m.is_near_duplicate && (
                            <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-600 dark:text-amber-300">
                              NEAR DUPLICATE
                            </span>
                          )}
                          <span className="font-mono font-bold text-indigo-500">
                            {(Number(m.cosine_similarity) * 100).toFixed(1)}%
                          </span>
                        </div>
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {/* BOQ Price Investigation (Feature 4) - Using Full Component */}
              {boqAnalysis?.available && (
                <motion.div 
                  variants={fadeUp}
                  initial="hidden"
                  animate="visible"
                  className="pt-4 border-t border-surface-100 dark:border-navy-700/60"
                >
                  <BOQAnalysis data={boqAnalysis as BOQAnalysisData} />
                </motion.div>
              )}

              {/* Tender Lifecycle & Cost Overrun Monitoring (Feature 5) */}
              {lifecycle && (
                <div className="pt-4 border-t border-surface-100 dark:border-navy-700/60 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-[10px] font-bold text-surface-400 uppercase tracking-widest">
                      Tender Lifecycle &amp; Post-Award Cost Monitoring
                    </p>
                    <span className={`text-[11px] font-mono font-bold ${lifecycle.cost_overrun_pct >= 15 ? "text-rose-500" : "text-emerald-500"}`}>
                      Overrun: {lifecycle.cost_overrun_pct}% ({lifecycle.currency} {Number(lifecycle.additional_expenditure || 0).toLocaleString()})
                    </span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-5 gap-2 text-[11px]">
                    {lifecycle.stages.map((st: any) => (
                      <div
                        key={st.stage}
                        className={`p-2.5 rounded-xl border ${
                          st.status === "flagged"
                            ? "bg-amber-500/10 border-amber-500/30 text-amber-700 dark:text-amber-300"
                            : "bg-surface-50 dark:bg-navy-800/60 border-surface-200 dark:border-navy-700"
                        }`}
                      >
                        <p className="font-bold truncate">{st.stage}</p>
                        <p className="text-[10px] opacity-80 mt-0.5">{st.detail}</p>
                      </div>
                    ))}
                  </div>
                  <p className="text-[11px] text-surface-500 dark:text-navy-400">{lifecycle.disclaimer}</p>
                </div>
              )}

              {/* Evidence-Grounded Investigation Assistant (Feature 6) */}
              <div className="pt-4 border-t border-surface-100 dark:border-navy-700/60 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[10px] font-bold text-surface-400 uppercase tracking-widest">
                    Investigation Assistant (DB &amp; Detector Grounded Only)
                  </p>
                  <span className="text-[10px] font-mono text-emerald-500">Verified Evidence Mode</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {[
                    "Why was this tender flagged?",
                    "What are the data limitations?",
                    "Any BOQ item anomalies?",
                    "Recommended next actions?",
                  ].map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => askAssistant(q)}
                      className="text-[11px] px-2.5 py-1 rounded-full bg-surface-100 dark:bg-navy-800 hover:bg-indigo-500/15 hover:text-indigo-500 border border-surface-200 dark:border-navy-700 transition-colors"
                    >
                      {q}
                    </button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={assistantQ}
                    onChange={(e) => setAssistantQ(e.target.value)}
                    placeholder="Ask a question grounded in tender records..."
                    className="input flex-1 text-xs py-1.5"
                  />
                  <button
                    type="button"
                    onClick={() => askAssistant()}
                    disabled={askingAssistant}
                    className="btn-primary text-xs px-3 py-1.5"
                  >
                    {askingAssistant ? "Querying…" : "Ask"}
                  </button>
                </div>
                {assistantResp && (
                  <div className="p-3.5 rounded-xl bg-indigo-500/5 border border-indigo-500/20 text-xs space-y-2">
                    <p className="text-surface-800 dark:text-navy-100 leading-relaxed">{assistantResp.answer}</p>
                    {assistantResp.supporting_records && (
                      <p className="text-[10px] font-mono text-surface-500">
                        Supporting DB records: Tender #{assistantResp.supporting_records.tender_id} · Bids [{assistantResp.supporting_records.bid_ids?.join(", ")}] · Relationships [{assistantResp.supporting_records.relationship_ids?.join(", ") || "none"}] · BOQ Items: {assistantResp.supporting_records.boq_items_count}
                      </p>
                    )}
                  </div>
                )}
              </div>

              {/* Chronological Evidence Timeline */}
              {(() => {
                const events: Array<{ date: string; label: string; detail: string; tone: string }> = [];
                if (tender.published_date) {
                  events.push({
                    date: tender.published_date.slice(0, 10),
                    label: "Tender Published",
                    detail: `${tender.department || "Department"} published notice (${tender.currency} ${Number(tender.estimated_value || 0).toLocaleString()}).`,
                    tone: "bg-indigo-500",
                  });
                }
                if (tender.deadline) {
                  events.push({
                    date: tender.deadline.slice(0, 10),
                    label: "Submission Deadline",
                    detail: `Bidding window closed for ${(tender as any).bids?.length ?? 0} participant(s).`,
                    tone: "bg-amber-500",
                  });
                }
                const bidsArr: any[] = (tender as any).bids || [];
                bidsArr.forEach((b) => {
                  const dt = (b.submission_date || b.created_at || "").slice(0, 10);
                  if (dt) {
                    events.push({
                      date: dt,
                      label: b.is_winner ? "Winning Bid Submitted" : "Bid Submitted",
                      detail: `${b.vendor_name || `Vendor #${b.vendor_id}`}: ${tender.currency} ${Number(b.bid_amount || 0).toLocaleString()}`,
                      tone: b.is_winner ? "bg-emerald-500" : "bg-surface-400",
                    });
                  }
                });
                if (ra?.scored_at) {
                  events.push({
                    date: ra.scored_at.slice(0, 10),
                    label: `Risk Assessment (${ra.risk_category.toUpperCase()})`,
                    detail: `Composite score ${(Number(ra.risk_score) <= 1 ? Number(ra.risk_score) * 100 : Number(ra.risk_score)).toFixed(1)}/100 via ${ra.model_version}.`,
                    tone: "bg-rose-500",
                  });
                }
                if (lifecycle?.amendment_count > 0 || lifecycle?.delay_days > 0) {
                  events.push({
                    date: (tender.updated_at || tender.created_at || new Date().toISOString()).slice(0, 10),
                    label: "Post-Award Execution Update",
                    detail: `${lifecycle.amendment_count} amendment(s), ${lifecycle.delay_days} delay days, ${lifecycle.cost_overrun_pct}% cost variance.`,
                    tone: "bg-purple-500",
                  });
                }
                events.sort((a, b) => a.date.localeCompare(b.date));
                if (!events.length) return null;
                return (
                  <div className="pt-4 border-t border-surface-100 dark:border-navy-700/60 space-y-2.5">
                    <p className="text-[10px] font-bold text-surface-400 uppercase tracking-widest">
                      Chronological Evidence Timeline ({events.length} Events)
                    </p>
                    <div className="space-y-2 pl-3 border-l-2 border-indigo-500/30">
                      {events.map((ev, idx) => (
                        <div key={idx} className="relative pl-3 text-xs">
                          <span className={`absolute -left-[19px] top-1.5 w-2.5 h-2.5 rounded-full ${ev.tone} ring-2 ring-white dark:ring-navy-900`} />
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[11px] text-indigo-500 font-bold">{ev.date}</span>
                            <span className="font-semibold text-surface-900 dark:text-white">{ev.label}</span>
                          </div>
                          <p className="text-[11px] text-surface-500 dark:text-navy-400">{ev.detail}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })()}

              {/* Methodology panels */}
              <div className="pt-4 border-t border-surface-100 dark:border-navy-700/60 space-y-2.5">
                <p className="text-[10px] font-bold text-surface-400 uppercase tracking-widest mb-2">Auditing Methodology Details</p>
                <HowItWorks example={PRICE_EXAMPLE} />
                <HowItWorks example={WINNER_EXAMPLE} />
                <HowItWorks example={RELATION_EXAMPLE} />
                <HowItWorks example={ROTATION_EXAMPLE} />
                <HowItWorks example={COVER_EXAMPLE} />
                <HowItWorks example={COMPLEMENTARY_EXAMPLE} />
              </div>

              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/40 border border-surface-200 dark:border-navy-700 text-[11px] text-surface-500 dark:text-navy-400">
                <strong>Known Limitations:</strong> Risk indicators are statistical triage signals to prioritize human audit review and do not constitute proof of misconduct or illegal activity.
              </div>

              {ra && (
                <p className="text-[10px] text-surface-400 dark:text-navy-500 font-data">
                  Detector Model: {ra.model_version} &middot; Assessment Registry #{ra.id}
                  {(ra as any)?.data_completeness && ` · Data Completeness: ${(ra as any).data_completeness.completeness_pct}%`}
                </p>
              )}
            </motion.div>
          ) : !scoring && (
            <div className="card-elevated backdrop-blur-md">
              <EmptyState
                preset="noRisk"
                title="Pending automated risk assessment"
                description="Click &quot;Run Fraud Risk Score&quot; to execute anomaly detection pipelines."
                action={
                  <motion.button whileTap={{ scale: 0.95 }} onClick={handleScore} className="btn-primary">
                    <Play size={14} /> Run Fraud Risk Score
                  </motion.button>
                }
              />
            </div>
          )}

          {/* Risk Analysis: Prescriptive Counterfactual Directives */}
          {cf && (
            <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated backdrop-blur-md space-y-4">
              <div className="flex items-center justify-between gap-3 border-b border-surface-100 dark:border-navy-700/60 pb-3">
                <div className="flex items-center gap-2">
                  <div className="p-2 rounded-xl bg-purple-500/10 text-purple-500 border border-purple-500/20">
                    <Scale size={16} />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-surface-900 dark:text-white flex items-center gap-2">
                      Prescriptive Counterfactual Remediation Directives
                      <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-purple-500/10 text-purple-400 border border-purple-500/20">
                        Analysis
                      </span>
                    </h3>
                    <p className="text-xs text-surface-500 dark:text-navy-400">
                      Minimal perturbation actionable directives to transition tender from high-risk to statutory compliance (Score &le; 25)
                    </p>
                  </div>
                </div>
                <div className="text-right flex-shrink-0">
                  <span className={`text-xs font-bold px-2.5 py-1 rounded-full border ${cf.status === "COMPLIANT"
                      ? "bg-emerald-500/10 text-emerald-500 border-emerald-500/30"
                      : "bg-rose-500/10 text-rose-500 border-rose-500/30"
                    }`}>
                    {cf.status === "COMPLIANT" ? "Statutory Compliant" : "Remediation Mandated"}
                  </span>
                </div>
              </div>

              {/* Score Reduction Targets */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-100 dark:border-navy-700/60">
                  <p className="text-[10px] font-bold text-surface-400 uppercase">Current Composite</p>
                  <p className="text-lg font-black font-data text-surface-900 dark:text-white mt-0.5">
                    {cf.current_score.toFixed(1)} / 100
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-100 dark:border-navy-700/60">
                  <p className="text-[10px] font-bold text-surface-400 uppercase">Target Ceiling</p>
                  <p className="text-lg font-black font-data text-emerald-500 mt-0.5">
                    &le; {cf.target_score.toFixed(1)} / 100
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-100 dark:border-navy-700/60">
                  <p className="text-[10px] font-bold text-surface-400 uppercase">Required Reduction</p>
                  <p className="text-lg font-black font-data text-purple-500 mt-0.5">
                    -{cf.required_reduction.toFixed(1)} pts
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-100 dark:border-navy-700/60">
                  <p className="text-[10px] font-bold text-surface-400 uppercase">Directive Policy</p>
                  <p className="text-xs font-bold font-data text-indigo-500 mt-1 truncate" title={cf.headline}>
                    {cf.headline || "Standard Vigilance"}
                  </p>
                </div>
              </div>

              {/* Actionable Directives list */}
              <div className="space-y-2 pt-2">
                <p className="text-xs font-bold text-surface-700 dark:text-navy-300">
                  Minimal Actionable Statutory Directives:
                </p>
                {cf.actionable_steps && cf.actionable_steps.length > 0 ? (
                  cf.actionable_steps.map((step, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-xl border border-indigo-200/60 dark:border-indigo-900/40 bg-indigo-50/40 dark:bg-indigo-950/20 flex items-start gap-3"
                    >
                      <div className="p-1 rounded-lg bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 mt-0.5 flex-shrink-0">
                        <CheckCircle2 size={13} />
                      </div>
                      <div className="text-xs space-y-1">
                        <p className="font-bold text-surface-900 dark:text-white">
                          Directive #{idx + 1}: {typeof step === "string" ? step : (step as any).directive || String(step)}
                        </p>
                        {typeof step === "object" && (step as any).rationale && (
                          <p className="text-surface-600 dark:text-navy-300">
                            {(step as any).rationale}
                          </p>
                        )}
                        {typeof step === "object" && (step as any).legal_basis && (
                          <p className="text-[11px] font-mono text-purple-600 dark:text-purple-400">
                            Statutory Reference: {(step as any).legal_basis}
                          </p>
                        )}
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-surface-500 italic">
                    This procurement notice satisfies statutory transparency rules.
                  </p>
                )}
              </div>
            </motion.div>
          )}

          {/* Risk Analysis: Interactive What-If Simulation Workbench */}
          <motion.div id="counterfactual-workbench" variants={fadeUp} initial="hidden" animate="visible" className="card-elevated backdrop-blur-md space-y-4">
            <div className="flex flex-col gap-3 border-b border-surface-100 dark:border-navy-700/60 pb-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <div className="p-2 rounded-xl bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
                    <Sliders size={16} />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-surface-900 dark:text-white flex items-center gap-2">
                      Interactive &ldquo;What-If&rdquo; Auditor Workbench
                      <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                        Live Simulation
                      </span>
                    </h3>
                    <p className="text-xs text-surface-500 dark:text-navy-400">
                      Test corrective interventions and observe real-time XGBoost model recalculation
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <motion.button
                    whileTap={{ scale: 0.95 }}
                    onClick={() => {
                      setWhatIfBidders(1);
                      setWhatIfDays(14);
                      setWhatIfDisqualify(true);
                      setWhatIfRecalc(null);
                    }}
                    className="text-xs px-3 py-1.5 rounded-lg border border-surface-300 dark:border-navy-700 text-surface-600 dark:text-navy-400 hover:bg-surface-50 dark:hover:bg-navy-800 transition-colors"
                  >
                    Reset
                  </motion.button>
                  <motion.button
                    whileTap={{ scale: 0.95 }}
                    onClick={handleSimulateWhatIf}
                    disabled={recalculating}
                    className="btn-primary text-xs px-3.5 py-2 flex items-center gap-1.5 rounded-xl shadow-glow-indigo"
                  >
                    <Sparkles size={13} className={recalculating ? "animate-spin" : ""} />
                    {recalculating ? "Evaluating…" : "Run Simulation"}
                  </motion.button>
                </div>
              </div>

              {/* Real Model Badge */}
              <div className="flex items-center gap-2 p-2 bg-purple-500/10 border border-purple-500/30 rounded-lg">
                <Sparkles size={14} className="text-purple-500 flex-shrink-0" />
                <p className="text-[11px] text-surface-700 dark:text-navy-300">
                  <strong className="text-purple-600 dark:text-purple-400">Real XGBoost Pipeline:</strong> Simulations run through the actual trained model ({ra?.model_version || 'v3.0'}), not mock calculations.
                  Original tender evidence remains unchanged — only scenario parameters are adjusted for counterfactual analysis.
                </p>
              </div>
            </div>

            {/* Slider Controls */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/40 border border-surface-100 dark:border-navy-700/60 space-y-1.5">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>Additional Bidders:</span>
                  <span className="font-mono font-bold text-indigo-500">+{whatIfBidders}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={5}
                  value={whatIfBidders}
                  onChange={e => setWhatIfBidders(parseInt(e.target.value))}
                  className="w-full accent-indigo-500 cursor-pointer"
                />
                <p className="text-[10px] text-surface-400">Inject independent non-affiliated tenderers</p>
              </div>

              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/40 border border-surface-100 dark:border-navy-700/60 space-y-1.5">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>Notice Extension:</span>
                  <span className="font-mono font-bold text-indigo-500">+{whatIfDays} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={30}
                  step={7}
                  value={whatIfDays}
                  onChange={e => setWhatIfDays(parseInt(e.target.value))}
                  className="w-full accent-indigo-500 cursor-pointer"
                />
                <p className="text-[10px] text-surface-400">Broaden competitive exposure window</p>
              </div>

              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/40 border border-surface-100 dark:border-navy-700/60 space-y-1.5 flex flex-col justify-between">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>Disqualify Cartel Ties:</span>
                  <span className={`font-mono font-bold ${whatIfDisqualify ? "text-emerald-500" : "text-surface-400"}`}>
                    {whatIfDisqualify ? "Active" : "Off"}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setWhatIfDisqualify(!whatIfDisqualify)}
                  className={`w-full py-1.5 px-3 rounded-lg text-xs font-bold transition-all border ${whatIfDisqualify
                      ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-500"
                      : "bg-surface-100 dark:bg-navy-700 border-surface-200 dark:border-navy-600 text-surface-600 dark:text-navy-300"
                    }`}
                >
                  {whatIfDisqualify ? "Excluding Conflicted Bidders" : "Allow All Bidders"}
                </button>
                <p className="text-[10px] text-surface-400">Filter shared directors &amp; bank accounts</p>
              </div>
            </div>

            {/* Simulation Preview Result */}
            {whatIfRecalc && (
              <motion.div
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className="p-4 rounded-xl border border-indigo-200 dark:border-indigo-900/50 bg-indigo-50/40 dark:bg-navy-800/80 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="text-xs font-bold text-surface-900 dark:text-white uppercase tracking-wider">
                      Simulated Counterfactual Assessment Outcome
                    </h4>
                    <p className="text-xs text-surface-500 dark:text-navy-400">
                      Attribution recalculated with corrective statutory interventions applied
                    </p>
                  </div>
                  <RiskBadge level={whatIfRecalc.simulated_category as RiskCategory} score={whatIfRecalc.simulated_composite / 100} size="sm" showScore />
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
                  <div>
                    <p className="text-[10px] text-surface-400">Original Score</p>
                    <p className="text-sm font-bold font-data text-surface-700 dark:text-navy-300">
                      {whatIfRecalc.original_composite.toFixed(1)} / 100
                    </p>
                  </div>
                  <div>
                    <p className="text-[10px] text-surface-400">Simulated Score</p>
                    <p className="text-sm font-bold font-data text-emerald-500">
                      {whatIfRecalc.simulated_composite.toFixed(1)} / 100
                    </p>
                  </div>
                  <div>
                    <p className="text-[10px] text-surface-400">Net Improvement</p>
                    <p className="text-sm font-bold font-data text-purple-500">
                      -{(whatIfRecalc.original_composite - whatIfRecalc.simulated_composite).toFixed(1)} pts
                    </p>
                  </div>
                  <div>
                    <p className="text-[10px] text-surface-400">Regulatory Status</p>
                    <p className={`text-xs font-bold ${whatIfRecalc.is_compliant ? "text-emerald-500" : "text-amber-500"}`}>
                      {whatIfRecalc.is_compliant ? "Compliant & Safe" : "Further Action Needed"}
                    </p>
                  </div>
                </div>

                {/* Detector-Level Changes */}
                {whatIfRecalc.simulated_sub_scores && (
                  <div className="mt-4 pt-4 border-t border-indigo-200 dark:border-indigo-900/50">
                    <p className="text-xs font-bold text-surface-700 dark:text-navy-300 mb-3 uppercase tracking-wide">
                      Detector-Level Impact Analysis
                    </p>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                      {Object.entries(whatIfRecalc.simulated_sub_scores).slice(0, 6).map(([key, simVal]) => {
                        const originalVal = (ra?.explanation_json as any)?.sub_scores?.[key] || 0;
                        const change = (originalVal as number) - (simVal as number);
                        const changePercent = originalVal > 0 ? ((change / (originalVal as number)) * 100) : 0;

                        return (
                          <div key={key} className="p-2 rounded-lg bg-surface-50 dark:bg-navy-900/50 border border-surface-200 dark:border-navy-700">
                            <p className="text-[10px] text-surface-500 dark:text-navy-400 capitalize truncate">
                              {key.replace(/_/g, ' ')}
                            </p>
                            <div className="flex items-baseline gap-2 mt-1">
                              <span className="text-xs font-bold font-data text-surface-800 dark:text-navy-200">
                                {(simVal as number).toFixed(1)}
                              </span>
                              {change !== 0 && (
                                <span className={`text-[10px] font-semibold ${change > 0 ? 'text-emerald-500' : 'text-amber-500'}`}>
                                  {change > 0 ? '−' : '+'}{Math.abs(change).toFixed(1)}
                                </span>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </motion.div>
            )}
          </motion.div>

          {/* Case notes */}
          <CaseNotes tenderId={tenderId} />
        </div>

        {/* Right column: Gauge + Sub-scores + Similar cases */}
        <div className="space-y-6">
          {/* Gauge card */}
          <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated flex flex-col items-center py-6 gap-4 backdrop-blur-md">
            <RiskGauge score={composite} category={risk} size={210} />
            <div className="w-full flex justify-center">
              <RiskBadge level={risk} size="lg" />
            </div>
          </motion.div>

          {/* Detected Evidence — Evidence-based Fraud Detection Display */}
          <motion.div variants={fadeUp} initial="hidden" animate="visible">
            <div className="mb-4">
              <h2 className="text-lg font-bold text-surface-900 dark:text-white flex items-center gap-2">
                <span className="p-2 rounded-lg bg-indigo-500/10 text-indigo-500">
                  <AlertTriangle size={18} />
                </span>
                Detected Evidence
              </h2>
              <p className="text-sm text-surface-500 dark:text-navy-400 mt-1">
                Supporting records, calculations, and investigative signals for each detected anomaly
              </p>
            </div>
            <DetectedEvidenceCard
              explain={explain}
              ra={ra}
              tenderId={tenderId}
              onNavigateVendor={(vendorId) => navigate(`/vendors/${vendorId}`)}
            />
          </motion.div>

          {/* Sub-scores */}
          {ra?.explanation_json && (
            <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated space-y-3.5 backdrop-blur-md">
              <h3 className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-widest">
                Detector Sub-Scores
              </h3>
              {Object.entries(ra.explanation_json.sub_scores ?? {}).map(([key, val]) => (
                <div key={key}>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-surface-700 dark:text-navy-300 font-medium capitalize">
                      {key.replace(/_/g, " ")}
                    </span>
                    <span className="font-data font-extrabold text-surface-800 dark:text-navy-100">
                      {(val as number).toFixed(1)}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-surface-100 dark:bg-navy-800 overflow-hidden">
                    <motion.div
                      className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-500 shadow-glow-indigo"
                      initial={{ width: 0 }}
                      animate={{ width: `${Math.min(val as number, 100)}%` }}
                      transition={{ duration: 0.8, ease: "easeOut", delay: 0.1 }}
                    />
                  </div>
                </div>
              ))}
            </motion.div>
          )}

          {/* Similar past cases */}
          <motion.div variants={fadeUp} initial="hidden" animate="visible">
            <SimilarCases tenderId={tenderId} />
          </motion.div>

          {/* Source doc */}
          {tender.source_document_url && (
            <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card text-xs backdrop-blur-md">
              <p className="label flex items-center gap-1.5">
                <FileText size={12} /> Original Procurement Notice
              </p>
              <a
                href={tender.source_document_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-indigo-600 dark:text-indigo-400 hover:underline break-all transition-colors flex items-center gap-1 font-semibold mt-1"
              >
                {tender.source_document_url} <ExternalLink size={11} />
              </a>
            </motion.div>
          )}
        </div>
      </div>
    </div>
  );
}

