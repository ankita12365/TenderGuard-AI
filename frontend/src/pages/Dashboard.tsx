import { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { TrendingUp, AlertTriangle, BarChart2, Unlock, RefreshCw, Sparkles, Filter } from "lucide-react";
import toast from "react-hot-toast";
import { fetchTenders, batchScore, fetchMarketConcentration } from "@/services/api";
import type { TenderListItem, RiskCategory } from "@/types";
import StatusCard from "@/components/StatusCard";
import RiskBadge from "@/components/RiskBadge";
import RiskDistributionChart from "@/components/RiskDistributionChart";
import DepartmentRiskChart from "@/components/DepartmentRiskChart";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import EmptyState from "@/components/EmptyState";
import { staggerContainer, fadeUp, rowVariants } from "@/lib/motion";

function riskFromScore(s?: number): RiskCategory {
  if (s == null) return "low";
  const v = s * 100;
  if (v >= 76) return "critical";
  if (v >= 51) return "high";
  if (v >= 26) return "medium";
  return "low";
}

function buildDistribution(tenders: TenderListItem[]) {
  const counts: Record<string, number> = { Low: 0, Medium: 0, High: 0, Critical: 0 };
  for (const t of tenders) {
    const cat = riskFromScore(t.risk_score);
    counts[cat.charAt(0).toUpperCase() + cat.slice(1)]++;
  }
  return Object.entries(counts).map(([level, count]) => ({ level, count }));
}

const STATUS_CHIP: Record<string, string> = {
  open: "bg-risk-lowBg text-risk-lowDark",
  awarded: "bg-indigo-50 text-indigo-700",
  closed: "bg-amber-50 text-amber-700",
  cancelled: "bg-surface-100 text-surface-500",
};

export default function Dashboard() {
  const [tenders, setTenders] = useState<TenderListItem[]>([]);
  const [hhiSegments, setHhiSegments] = useState<any[]>([]);
  const [selectedDept, setSelectedDept] = useState<string>("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reseeding, setReseeding] = useState(false);
  const [hoveredRow, setHoveredRow] = useState<number | null>(null);

  const load = () => {
    setLoading(true); setError(null);
    fetchTenders(0, 200)
      .then(setTenders)
      .catch(e => setError(e instanceof Error ? e.message : "Failed to load."))
      .finally(() => setLoading(false));
    fetchMarketConcentration().then(setHhiSegments).catch(() => { });
  };

  useEffect(load, []);

  // Unique departments for dropdown
  const departments = useMemo(() => {
    const set = new Set<string>();
    tenders.forEach(t => { if (t.department) set.add(t.department); });
    return Array.from(set).sort();
  }, [tenders]);

  // Filtered tenders based on selected ministry
  const displayedTenders = useMemo(() => {
    if (selectedDept === "ALL") return tenders;
    return tenders.filter(t => t.department === selectedDept);
  }, [tenders, selectedDept]);

  const handleBatchScore = async () => {
    setReseeding(true);
    try {
      const r = await batchScore();
      toast.success(`Scored ${r.scored} tender(s) (${r.skipped} skipped).`);
      load();
    } catch {
      toast.error("Scoring failed.");
    } finally {
      setReseeding(false);
    }
  };

  if (loading) return <LoadingSpinner message="Loading dashboard…" />;

  const scored = displayedTenders.filter(t => t.risk_score != null);
  const highCrit = displayedTenders.filter(t => { const s = (t.risk_score ?? 0) * 100; return s >= 51; });
  const flaggedContractValue = highCrit.reduce((acc, t) => acc + (t.estimated_value ?? 0), 0);
  const avgScore = scored.length
    ? scored.reduce((s, t) => s + (t.risk_score ?? 0), 0) / scored.length * 100
    : 0;

  return (
    <div className="space-y-7">
      {/* Header & Ministry Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <motion.h1
            initial={{ opacity: 0, y: -16, filter: "blur(6px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            transition={{ duration: 0.45, ease: [0.22, 0.03, 0.26, 1] }}
            className="page-title flex items-center gap-2"
          >
            Intelligence Dashboard
            <motion.span
              animate={{ rotate: [0, 10, -10, 0], scale: [1, 1.1, 1] }}
              transition={{ repeat: Infinity, duration: 4, ease: "easeInOut" }}
            >
              <Sparkles size={20} className="text-indigo-400" />
            </motion.span>
          </motion.h1>
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.15 }}
            className="page-subtitle"
          >
            Real-time government tender risk overview {selectedDept !== "ALL" ? `· ${selectedDept}` : ""}
          </motion.p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Department Filter Dropdown */}
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Ministry:</span>
            <select
              value={selectedDept}
              onChange={e => setSelectedDept(e.target.value)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Ministries ({departments.length})</option>
              {departments.map(d => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          <motion.button
            whileHover={{ scale: 1.05, boxShadow: "0 4px 14px rgba(99,102,241,0.3)" }}
            whileTap={{ scale: 0.95 }}
            onClick={handleBatchScore}
            disabled={reseeding}
            className="btn-secondary text-xs flex items-center gap-1.5 py-1.5 px-2.5"
          >
            <motion.span animate={reseeding ? { rotate: 360 } : {}} transition={{ repeat: Infinity, duration: 1, ease: "linear" }}>
              <RefreshCw size={12} />
            </motion.span>
            {reseeding ? "Scoring…" : "Score Unscored"}
          </motion.button>
        </div>
      </div>

      <AnimatePresence>{error && <ErrorBanner message={error} onRetry={load} />}</AnimatePresence>

      {/* KPI row */}
      <motion.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-2 lg:grid-cols-4 gap-4"
      >
        <StatusCard title="Total Tenders" value={displayedTenders.length} index={0} icon={<BarChart2 size={18} />} subtitle={`${scored.length} scored`} />
        <StatusCard title="High / Critical" value={highCrit.length} index={1} icon={<AlertTriangle size={18} />} variant={highCrit.length > 0 ? "danger" : "success"} subtitle={displayedTenders.length > 0 ? `${((highCrit.length / displayedTenders.length) * 100).toFixed(0)}% of filtered` : "0% of filtered"} />
        <StatusCard title="Flagged Value (Triage)" value={`$${(flaggedContractValue / 1e6).toFixed(2)}M`} index={2} icon={<TrendingUp size={18} />} variant={flaggedContractValue > 0 ? "warning" : "success"} subtitle="Flagged contract value (not confirmed loss)" />
        <StatusCard title="Avg Risk Score" value={parseFloat(avgScore.toFixed(1))} index={3} icon={<Unlock size={18} />} variant={avgScore >= 51 ? "danger" : avgScore >= 26 ? "warning" : "success"} subtitle={`${displayedTenders.filter(t => t.status === "open").length} open · ${displayedTenders.filter(t => t.status === "awarded").length} awarded`} />
      </motion.div>

      {/* HHI Market Concentration Segments */}
      {hhiSegments.length > 0 && (
        <div className="card-elevated p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-surface-700 dark:text-navy-200">
                Segment Market Concentration (HHI Analysis)
              </h3>
              <p className="text-xs text-surface-400 dark:text-navy-500">
                Herfindahl-Hirschman Index across comparable department + category procurement segments (&ge; 2500 = highly concentrated)
              </p>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            {hhiSegments.slice(0, 6).map((seg) => (
              <div key={seg.segment} className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold truncate text-surface-900 dark:text-white">{seg.segment}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold font-mono ${seg.hhi >= 2500 ? "bg-red-500/15 text-red-500" : seg.hhi >= 1500 ? "bg-amber-500/15 text-amber-500" : "bg-emerald-500/15 text-emerald-500"
                    }`}>
                    HHI {seg.hhi}
                  </span>
                </div>
                <p className="text-[11px] text-surface-500 dark:text-navy-400 truncate">
                  Top winner: {seg.top_vendor_name} ({seg.top_vendor_share_pct}% of {seg.total_awards} awards)
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <motion.div
          initial={{ opacity: 0, x: -30 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2, duration: 0.5 }}
        >
          <RiskDistributionChart data={buildDistribution(displayedTenders)} />
        </motion.div>
        <motion.div
          initial={{ opacity: 0, x: 30 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.3, duration: 0.5 }}
        >
          <DepartmentRiskChart tenders={displayedTenders} />
        </motion.div>
      </div>

      {/* High-risk table */}
      <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h3 className="text-sm font-bold text-surface-700 dark:text-navy-200">
              High &amp; Critical Risk Tenders
            </h3>
            <p className="text-xs text-surface-400 dark:text-navy-500 mt-0.5">
              Tenders requiring immediate attention
            </p>
          </div>
          <motion.div whileHover={{ x: 3 }} transition={{ duration: 0.15 }}>
            <Link to="/tenders" className="text-xs text-indigo-600 hover:text-indigo-500 font-semibold transition-colors">
              View all →
            </Link>
          </motion.div>
        </div>

        {highCrit.length === 0 ? (
          <EmptyState
            preset="noRisk"
            title="No high-risk tenders"
            description="Run batch scoring from the Data Upload page to populate risk assessments."
          />
        ) : (
          <div className="overflow-x-auto -mx-5">
            <table className="w-full min-w-[560px]">
              <thead>
                <tr>
                  <th className="table-header pl-5">Tender</th>
                  <th className="table-header">Department</th>
                  <th className="table-header">Value</th>
                  <th className="table-header">Status</th>
                  <th className="table-header pr-5 text-right">Risk</th>
                </tr>
              </thead>
              <motion.tbody variants={staggerContainer} initial="hidden" animate="visible">
                {highCrit.slice(0, 8).map((t, i) => (
                  <motion.tr
                    key={t.id}
                    custom={i}
                    variants={rowVariants}
                    onHoverStart={() => setHoveredRow(t.id)}
                    onHoverEnd={() => setHoveredRow(null)}
                    className="transition-colors relative"
                    style={{ backgroundColor: hoveredRow === t.id ? "rgba(99,102,241,0.04)" : undefined }}
                  >
                    {/* Left accent border on hover */}
                    <AnimatePresence>
                      {hoveredRow === t.id && (
                        <motion.td
                          className="absolute left-0 top-0 bottom-0 w-0.5 bg-indigo-500 rounded-full"
                          initial={{ scaleY: 0 }}
                          animate={{ scaleY: 1 }}
                          exit={{ scaleY: 0 }}
                          transition={{ duration: 0.15 }}
                        />
                      )}
                    </AnimatePresence>
                    <td className="table-cell pl-5">
                      <Link
                        to={`/tenders/${t.id}`}
                        className="text-indigo-600 hover:text-indigo-500 font-semibold text-sm line-clamp-1 transition-colors"
                        title={t.title}
                      >
                        {t.title.length > 52 ? t.title.slice(0, 52) + "…" : t.title}
                      </Link>
                      <p className="text-[11px] text-surface-400 dark:text-navy-500 font-data mt-0.5">#{t.id}</p>
                    </td>
                    <td className="table-cell text-xs">{t.department ?? "—"}</td>
                    <td className="table-cell tabular-nums text-xs font-data">
                      {t.estimated_value != null ? `${t.currency} ${t.estimated_value.toLocaleString()}` : "—"}
                    </td>
                    <td className="table-cell">
                      <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${STATUS_CHIP[t.status] ?? STATUS_CHIP.closed}`}>
                        {t.status.charAt(0).toUpperCase() + t.status.slice(1)}
                      </span>
                    </td>
                    <td className="table-cell pr-5 text-right">
                      <RiskBadge level={riskFromScore(t.risk_score)} score={t.risk_score} showScore />
                    </td>
                  </motion.tr>
                ))}
              </motion.tbody>
            </table>
          </div>
        )}
      </motion.div>
    </div>
  );
}
