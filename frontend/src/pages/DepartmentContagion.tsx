import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
  Network, ArrowRight, Building2,
  RefreshCw, Sparkles, Layers, ShieldAlert, AlertTriangle
} from "lucide-react";
import { fetchDepartmentContagion } from "@/services/api";
import type { ContagionResponse } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";

// ── Colour helpers for 0–100 contagion scores ─────────────────────────────────
function cellColor(val: number): string {
  if (val >= 50) return "bg-red-600/80    text-white font-bold";
  if (val >= 30) return "bg-red-400/60    text-red-900 font-bold";
  if (val >= 15) return "bg-amber-400/60  text-amber-900 font-semibold";
  if (val >= 7)  return "bg-yellow-300/50 text-yellow-900 font-medium";
  if (val > 0)   return "bg-indigo-200/40 text-indigo-800";
  return "text-surface-300 dark:text-navy-700";
}

function tierBadge(tier: string) {
  return tier === "CRITICAL"
    ? "bg-red-500 text-white"
    : "bg-amber-500 text-white";
}

export default function DepartmentContagion() {
  const [data,    setData]    = useState<ContagionResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState<string | null>(null);
  const [filterDept,   setFilterDept]   = useState("all");
  const [filterVendor, setFilterVendor] = useState("all");

  const load = async () => {
    try {
      setLoading(true); setError(null);
      setData(await fetchDepartmentContagion());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load contagion analysis");
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const filteredCorridors = (data?.high_risk_corridors || []).filter(c => {
    if (filterDept !== "all" && c.source !== filterDept && c.target !== filterDept) return false;
    if (filterVendor !== "all" && !c.shared_vendors.some(v => v.toLowerCase().includes(filterVendor.toLowerCase()))) return false;
    return true;
  });

  const filteredSpreaders = (data?.super_spreader_vendors || []).filter(v => {
    if (filterDept !== "all" && !v.active_departments.includes(filterDept)) return false;
    if (filterVendor !== "all" && !v.vendor_name.toLowerCase().includes(filterVendor.toLowerCase())) return false;
    return true;
  });

  return (
    <div className="space-y-6">

      {/* ── Research Warning Banner ────────────────────────────────────────── */}
      <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 flex items-start gap-3">
        <AlertTriangle size={20} className="text-amber-500 mt-0.5 flex-shrink-0" />
        <div>
          <h3 className="text-sm font-bold text-amber-600 dark:text-amber-400">
            Research Prototype — Not Production Validated
          </h3>
          <p className="text-xs text-surface-600 dark:text-navy-400 mt-1">
            This risk contagion model is an experimental research module. 
            The bipartite diffusion algorithm has not been validated against real-world procurement corruption patterns. 
            Results should be treated as exploratory analysis only, not as evidence for regulatory action.
          </p>
        </div>
      </div>

      {/* ── Header ───────────────────────────────────────────────────────────── */}
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 pb-4 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Risk Analysis
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-500/10 text-amber-500 border border-amber-500/20 flex items-center gap-1">
              <Sparkles size={11} /> Bipartite Diffusion Model
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white">
            Cross-Department Risk Contagion Propagation
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-1 max-w-2xl">
            Bipartite network diffusion quantifying how corrupt vendor cartels in one
            municipal department spread systemic exposure into other public ministries.
          </p>
        </div>
        <button onClick={load} disabled={loading}
          className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold
                     bg-surface-100 hover:bg-surface-200 dark:bg-navy-800 dark:hover:bg-navy-700
                     text-surface-700 dark:text-navy-200 transition-colors shadow-sm flex-shrink-0">
          <RefreshCw size={14} className={loading ? "animate-spin text-indigo-500" : ""} />
          Recalculate Contagion
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <LoadingSpinner message="Simulating bipartite network risk propagation…" />
      ) : data ? (
        <>
          {/* ── Filter bar ───────────────────────────────────────────────────── */}
          <div className="bg-surface-100/70 dark:bg-navy-900/60 backdrop-blur-md p-4 rounded-2xl
                          border border-surface-200 dark:border-navy-800 flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Filter by Ministry:</span>
              <select value={filterDept} onChange={e => setFilterDept(e.target.value)}
                className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border
                           border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold">
                <option value="all">All Ministries (Global Diffusion Analysis)</option>
                {data.departments.map(d => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Super-Spreader Vendor:</span>
              <select value={filterVendor} onChange={e => setFilterVendor(e.target.value)}
                className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border
                           border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold max-w-xs">
                <option value="all">All Super-Spreaders (Broad Scope)</option>
                {data.super_spreader_vendors.map(v => (
                  <option key={v.vendor_name} value={v.vendor_name}>
                    {v.vendor_name} ({v.departments_count} depts, Risk: {v.average_risk.toFixed(1)})
                  </option>
                ))}
              </select>
            </div>
            {(filterDept !== "all" || filterVendor !== "all") && (
              <button onClick={() => { setFilterDept("all"); setFilterVendor("all"); }}
                className="text-xs text-indigo-500 hover:text-indigo-400 font-semibold">
                ✕ Clear filters
              </button>
            )}
          </div>

          {/* ── KPI cards ────────────────────────────────────────────────────── */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {/* Fragility */}
            <motion.div initial={{ opacity:0, y:10 }} animate={{ opacity:1, y:0 }} transition={{ delay:0.05 }}
              className={`p-5 rounded-2xl border shadow-sm backdrop-blur-md ${
                data.systemic_fragility_index >= 50
                  ? "bg-red-500/10 border-red-400/40"
                  : data.systemic_fragility_index >= 20
                  ? "bg-amber-500/10 border-amber-400/40"
                  : "bg-surface-100/60 dark:bg-navy-900/40 border-surface-200 dark:border-navy-800"
              }`}>
              <span className="text-[10px] uppercase font-bold text-surface-400 dark:text-navy-500 block">
                Systemic Fragility Index
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className={`text-3xl font-black tabular-nums ${
                  data.systemic_fragility_index >= 50 ? "text-red-500"
                  : data.systemic_fragility_index >= 20 ? "text-amber-500"
                  : "text-emerald-500"
                }`}>
                  {data.systemic_fragility_index.toFixed(1)}
                </span>
                <span className="text-surface-400 text-sm">/100</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  data.fragility_status === "ELEVATED" ? "bg-red-500/20 text-red-500 border border-red-500/30"
                  : data.fragility_status === "MODERATE" ? "bg-amber-500/20 text-amber-500 border border-amber-500/30"
                  : "bg-emerald-500/20 text-emerald-500 border border-emerald-500/30"
                }`}>
                  {data.fragility_status}
                </span>
              </div>
              <span className="text-[10px] text-surface-500 dark:text-navy-400 mt-1 block">
                Cross-ministry cartel spillover probability
              </span>
            </motion.div>

            {/* Super-spreaders */}
            <motion.div initial={{ opacity:0, y:10 }} animate={{ opacity:1, y:0 }} transition={{ delay:0.1 }}
              className={`p-5 rounded-2xl border shadow-sm backdrop-blur-md ${
                filteredSpreaders.length > 0
                  ? "bg-red-500/10 border-red-400/40"
                  : "bg-surface-100/60 dark:bg-navy-900/40 border-surface-200 dark:border-navy-800"
              }`}>
              <span className="text-[10px] uppercase font-bold text-surface-400 dark:text-navy-500 block">
                Super-Spreader Vendors
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className={`text-3xl font-black tabular-nums ${filteredSpreaders.length > 0 ? "text-red-500" : "text-surface-600 dark:text-navy-300"}`}>
                  {filteredSpreaders.length}
                </span>
                <span className="text-xs text-surface-500 dark:text-navy-400">
                  {filteredSpreaders.length === data.super_spreader_vendors.length ? "flagged entities" : "matching filter"}
                </span>
              </div>
              <span className="text-[10px] text-surface-500 dark:text-navy-400 mt-1 block">
                Active in 2+ departments with risk &gt; 15
              </span>
            </motion.div>

            {/* Corridors */}
            <motion.div initial={{ opacity:0, y:10 }} animate={{ opacity:1, y:0 }} transition={{ delay:0.15 }}
              className={`p-5 rounded-2xl border shadow-sm backdrop-blur-md ${
                filteredCorridors.length > 0
                  ? "bg-indigo-500/10 border-indigo-400/40"
                  : "bg-surface-100/60 dark:bg-navy-900/40 border-surface-200 dark:border-navy-800"
              }`}>
              <span className="text-[10px] uppercase font-bold text-surface-400 dark:text-navy-500 block">
                High-Exposure Corridors
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className={`text-3xl font-black tabular-nums ${filteredCorridors.length > 0 ? "text-indigo-500" : "text-surface-600 dark:text-navy-300"}`}>
                  {filteredCorridors.length}
                </span>
                <span className="text-xs text-surface-500 dark:text-navy-400">
                  {filteredCorridors.length === data.high_risk_corridors.length ? "jurisdictional vectors" : "matching filter"}
                </span>
              </div>
              <span className="text-[10px] text-surface-500 dark:text-navy-400 mt-1 block">
                Direct cross-contamination channels
              </span>
            </motion.div>
          </div>

          {/* ── Flagged Entities Banner ──────────────────────────────────────── */}
          {filteredSpreaders.length > 0 && (
            <motion.div initial={{ opacity:0, y:8 }} animate={{ opacity:1, y:0 }} transition={{ delay:0.2 }}
              className="rounded-2xl border border-red-500/40 bg-red-500/5 p-4">
              <div className="flex items-center gap-2 mb-3">
                <ShieldAlert size={16} className="text-red-500" />
                <h3 className="text-sm font-bold text-red-700 dark:text-red-400">
                  ⚠️ Flagged Entities — Multi-Department Exposure
                </h3>
                <span className="ml-auto text-[10px] font-bold px-2 py-0.5 rounded-full bg-red-500/20 text-red-500 border border-red-500/30">
                  {filteredSpreaders.length} VENDOR{filteredSpreaders.length > 1 ? "S" : ""} FLAGGED
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                {filteredSpreaders.map((v, i) => (
                  <div key={i}
                    className={`flex items-center gap-2 px-3 py-2 rounded-xl border text-xs font-semibold
                                shadow-sm ${v.exposure_tier === "CRITICAL"
                                  ? "bg-red-500/15 border-red-500/40 text-red-700 dark:text-red-300"
                                  : "bg-amber-500/10 border-amber-500/30 text-amber-700 dark:text-amber-300"}`}>
                    <AlertTriangle size={12} />
                    <span>{v.vendor_name}</span>
                    <span className={`text-[10px] px-1.5 py-0.5 rounded font-bold ${tierBadge(v.exposure_tier)}`}>
                      {v.exposure_tier}
                    </span>
                    <span className="text-[10px] opacity-70">{v.departments_count} depts · {v.average_risk.toFixed(0)}/100</span>
                  </div>
                ))}
              </div>
            </motion.div>
          )}

          {/* ── Corridors + Super-spreaders grid ─────────────────────────────── */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

            {/* Corridors */}
            <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl
                            border border-surface-200 dark:border-navy-800 p-5 shadow-sm">
              <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800 mb-3">
                <div className="flex items-center gap-2">
                  <ArrowRight size={16} className="text-indigo-500" />
                  <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                    Primary Contagion Vectors ({filteredCorridors.length})
                  </h3>
                </div>
                <span className="text-[10px] text-surface-400">Source → Target Ministry</span>
              </div>
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {filteredCorridors.length === 0 ? (
                  <p className="text-center text-xs text-surface-400 py-6">No contagion vectors matching current selection.</p>
                ) : filteredCorridors.map((c, i) => (
                  <motion.div key={i}
                    initial={{ opacity:0, x:-8 }} animate={{ opacity:1, x:0 }} transition={{ delay: i*0.04 }}
                    className={`p-3 rounded-xl flex items-center justify-between gap-3 text-xs border ${
                      c.contagion_score >= 50 ? "bg-red-500/10 border-red-400/30"
                      : c.contagion_score >= 20 ? "bg-amber-500/10 border-amber-400/30"
                      : "bg-surface-200/40 dark:bg-navy-950/40 border-surface-200 dark:border-navy-800"
                    }`}>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-bold text-surface-800 dark:text-navy-100 truncate">
                        <span className="truncate max-w-[110px]">{c.source}</span>
                        <ArrowRight size={11} className="text-indigo-500 flex-shrink-0" />
                        <span className="truncate max-w-[110px]">{c.target}</span>
                      </div>
                      <span className="text-[10px] text-surface-400 dark:text-navy-500 mt-0.5 block">
                        {c.shared_vendors_count} shared vendor(s):&nbsp;
                        {c.shared_vendors.slice(0,2).join(", ")}{c.shared_vendors.length > 2 ? "…" : ""}
                      </span>
                    </div>
                    <span className={`text-xs font-black px-2 py-0.5 rounded font-mono flex-shrink-0 ${
                      c.contagion_score >= 50 ? "bg-red-500 text-white"
                      : c.contagion_score >= 20 ? "bg-amber-500 text-white"
                      : "bg-indigo-500/20 text-indigo-600 dark:text-indigo-300 border border-indigo-400/30"
                    }`}>
                      {c.contagion_score.toFixed(1)}
                    </span>
                  </motion.div>
                ))}
              </div>
            </div>

            {/* Super-spreaders */}
            <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl
                            border border-surface-200 dark:border-navy-800 p-5 shadow-sm">
              <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800 mb-3">
                <div className="flex items-center gap-2">
                  <Building2 size={16} className="text-red-500" />
                  <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                    Multi-Department Super-Spreader Vendors
                  </h3>
                </div>
                <span className="text-[10px] text-surface-400">Cross-Ministry Reach</span>
              </div>
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {filteredSpreaders.length === 0 ? (
                  <p className="text-center text-xs text-surface-400 py-6">No super-spreaders matching current selection.</p>
                ) : filteredSpreaders.map((v, i) => (
                  <motion.div key={i}
                    initial={{ opacity:0, x:8 }} animate={{ opacity:1, x:0 }} transition={{ delay: i*0.04 }}
                    className={`p-3 rounded-xl flex items-center justify-between gap-3 text-xs border ${
                      v.exposure_tier === "CRITICAL"
                        ? "bg-red-500/10 border-red-400/30"
                        : "bg-amber-500/10 border-amber-400/30"
                    }`}>
                    <div className="min-w-0">
                      <span className="font-bold text-surface-800 dark:text-navy-100 block truncate">{v.vendor_name}</span>
                      <span className="text-[10px] text-surface-400 dark:text-navy-500 mt-0.5 block">
                        Active across {v.departments_count} ministries:&nbsp;
                        {v.active_departments.slice(0,2).join(", ")}{v.departments_count > 2 ? "…" : ""}
                      </span>
                    </div>
                    <div className="flex flex-col items-end gap-1 flex-shrink-0">
                      <span className={`text-[10px] font-black px-2 py-0.5 rounded ${tierBadge(v.exposure_tier)}`}>
                        {v.exposure_tier}
                      </span>
                      <span className={`text-xs font-black font-mono ${
                        v.average_risk >= 60 ? "text-red-500" : "text-amber-500"
                      }`}>
                        {v.average_risk.toFixed(1)}/100
                      </span>
                    </div>
                  </motion.div>
                ))}
              </div>
            </div>
          </div>

          {/* ── Heatmap ──────────────────────────────────────────────────────── */}
          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl
                          border border-surface-200 dark:border-navy-800 p-5 shadow-sm">
            <div className="flex items-center justify-between pb-3 mb-3 border-b border-surface-200 dark:border-navy-800">
              <div className="flex items-center gap-2">
                <Layers size={16} className="text-indigo-500" />
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Cross-Department Contagion Exposure Heatmap
                </h3>
              </div>
              <span className="text-[10px] text-surface-400">
                Rows = Contaminating Ministry → Columns = Target Ministry
              </span>
            </div>

            {/* Colour legend */}
            <div className="flex flex-wrap items-center gap-3 mb-4 text-[10px]">
              {[
                { label: "≥ 50 (Critical)", cls: "bg-red-600/80" },
                { label: "30–49 (High)",    cls: "bg-red-400/60" },
                { label: "15–29 (Medium)",  cls: "bg-amber-400/60" },
                { label: "7–14 (Low)",      cls: "bg-yellow-300/50" },
                { label: "1–6 (Trace)",     cls: "bg-indigo-200/40" },
              ].map(s => (
                <div key={s.label} className="flex items-center gap-1.5 font-semibold text-surface-600 dark:text-navy-300">
                  <div className={`w-4 h-3 rounded ${s.cls}`} />
                  {s.label}
                </div>
              ))}
            </div>

            <div className="overflow-x-auto">
              <table className="text-left text-xs border-collapse w-full">
                <thead>
                  <tr className="border-b border-surface-200 dark:border-navy-800 text-[10px] font-bold text-surface-500 dark:text-navy-400">
                    <th className="py-2.5 px-3 min-w-[160px] sticky left-0 bg-surface-50 dark:bg-navy-900 z-10">
                      Ministry / Department
                    </th>
                    {data.departments.map(d => (
                      <th key={d} className="py-2.5 px-2 text-center min-w-[70px]" title={d}>
                        {d.length > 12 ? d.slice(0,11) + "…" : d}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-100 dark:divide-navy-800/50">
                  {data.matrix.map((row, ri) => (
                    <motion.tr key={row.source_department}
                      initial={{ opacity:0 }} animate={{ opacity:1 }} transition={{ delay: ri*0.02 }}
                      className="hover:bg-surface-200/20 dark:hover:bg-navy-900/40 transition-colors">
                      <td className="py-2 px-3 font-semibold text-surface-800 dark:text-navy-200 sticky left-0 bg-surface-50 dark:bg-navy-900 z-10 whitespace-nowrap">
                        {row.source_department}
                      </td>
                      {data.departments.map(d => {
                        const val = row.targets[d] ?? 0;
                        const isSelf = row.source_department === d;
                        return (
                          <td key={d} className={`py-2 px-2 text-center font-mono transition-colors ${isSelf ? "bg-surface-200/30 dark:bg-navy-950/40 text-surface-300 dark:text-navy-700" : cellColor(val)}`}
                            title={isSelf ? "—" : `${row.source_department} → ${d}: ${val.toFixed(1)}`}>
                            {isSelf ? "—" : val > 0 ? val.toFixed(1) : "·"}
                          </td>
                        );
                      })}
                    </motion.tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* ── Summary ──────────────────────────────────────────────────────── */}
          {data.summary && (
            <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 px-4 py-3 text-sm
                            text-indigo-800 dark:text-indigo-300 font-medium">
              <Network size={14} className="inline mr-2 opacity-70" />
              {data.summary}
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}

