import { useState, useEffect, useRef, useCallback } from "react";
import { motion } from "framer-motion";
import {
  Play, ShieldAlert, Cpu, Sparkles, Sliders, CheckCircle2,
  BarChart3, Terminal, RefreshCw
} from "lucide-react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis,
  CartesianGrid, Tooltip, Legend
} from "recharts";
import { runBidRiggingSimulation } from "@/services/api";
import type { SimulationResult } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";

// ── Scheme definitions ────────────────────────────────────────────────────────
const SCHEMES = [
  {
    id:          "bid_rotation",
    name:        "Cyclical Bid Rotation (Carousel)",
    description: "Cartel rotates winning contract awards systematically across consecutive tenders.",
    badge:       "Ring Sequence",
    color:       "text-indigo-500",
  },
  {
    id:          "cover_bidding",
    name:        "Cover / Courtesy Bidding",
    description: "Conspirators submit inflated token bids (+1.5%–4.5%) to create the illusion of competition.",
    badge:       "Token Decoys",
    color:       "text-amber-500",
  },
  {
    id:          "complementary_bidding",
    name:        "Complementary Bidding",
    description: "Bids clustered within a suspiciously tight band (+/−0.3%) to justify inflated estimates.",
    badge:       "Symmetric Cluster",
    color:       "text-pink-500",
  },
  {
    id:          "price_suppression",
    name:        "Price Suppression / Predatory Ring",
    description: "Aggressive below-cost bids followed by contractor variation claims.",
    badge:       "Statistical Outlier",
    color:       "text-red-500",
  },
];

const PRESET_SCENARIOS = [
  { id: "custom",    name: "— Custom User Parameters —",                          scheme: "bid_rotation",         vendors: 4,  tenders: 8,  noise: 0.15, dept: "Public Works & Transportation" },
  { id: "carousel",  name: "Scenario 1: 4-Vendor GeBIZ Carousel",                 scheme: "bid_rotation",         vendors: 4,  tenders: 8,  noise: 0.15, dept: "Public Works & Transportation" },
  { id: "cover",     name: "Scenario 2: Healthcare PPE Cover-Bidding Syndicate",   scheme: "cover_bidding",        vendors: 6,  tenders: 12, noise: 0.25, dept: "Ministry of Health & Medical Services" },
  { id: "cluster",   name: "Scenario 3: IT Cloud Migration Price Clustering",      scheme: "complementary_bidding",vendors: 3,  tenders: 6,  noise: 0.05, dept: "Department of Information Technology" },
  { id: "suppress",  name: "Scenario 4: High-Noise Predatory Evasion Ring",        scheme: "price_suppression",    vendors: 5,  tenders: 10, noise: 0.35, dept: "National Roads Authority" },
];

const DEPARTMENTS = [
  "Public Works & Transportation",
  "Department of Information Technology",
  "National Roads Authority",
  "Ministry of Health & Medical Services",
  "Department of Defence Procurement",
  "Ministry of Finance",
];

export default function BidRiggingSimulator() {
  const [selectedPreset, setSelectedPreset] = useState("carousel");
  const [scheme,      setScheme]      = useState("bid_rotation");
  const [numVendors,  setNumVendors]  = useState(4);
  const [numTenders,  setNumTenders]  = useState(8);
  const [noiseLevel,  setNoiseLevel]  = useState(0.15);
  const [department,  setDepartment]  = useState("Public Works & Transportation");

  const [loading,  setLoading]  = useState(false);
  const [error,    setError]    = useState<string | null>(null);
  const [result,   setResult]   = useState<SimulationResult | null>(null);

  // ── Debounced auto-run whenever params change ──────────────────────────────
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const runSim = useCallback(async (
    sc: string, nv: number, nt: number, nl: number, dept: string
  ) => {
    try {
      setLoading(true); setError(null);
      const res = await runBidRiggingSimulation({
        scheme: sc, num_vendors: nv, num_tenders: nt,
        noise_level: nl, department: dept,
      });
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Simulation failed.");
    } finally { setLoading(false); }
  }, []);

  // Auto-run on any param change with 600 ms debounce
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      runSim(scheme, numVendors, numTenders, noiseLevel, department);
    }, 600);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [scheme, numVendors, numTenders, noiseLevel, department]);

  const applyPreset = (presetId: string) => {
    setSelectedPreset(presetId);
    const p = PRESET_SCENARIOS.find(x => x.id === presetId);
    if (p && p.id !== "custom") {
      setScheme(p.scheme);
      setNumVendors(p.vendors);
      setNumTenders(p.tenders);
      setNoiseLevel(p.noise);
      setDepartment(p.dept);
    }
  };

  return (
    <div className="space-y-6">

      {/* ── Header ───────────────────────────────────────────────────────────── */}
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 pb-4 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Patent Novelty Claim 4
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 flex items-center gap-1">
              <Sparkles size={11} /> Adversarial Stress-Testing Lab
            </span>
            {loading && (
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-500/10 text-amber-500 border border-amber-500/20 flex items-center gap-1">
                <RefreshCw size={11} className="animate-spin" /> Live re-computing…
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white">
            Bid-Rigging Simulation &amp; Calibration Lab
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-1 max-w-2xl">
            Empirical stress-testing of AI detection boundaries against synthetic corruption topologies.
            <span className="ml-1 text-indigo-500 font-semibold">Graph updates live as you drag the sliders.</span>
          </p>
        </div>

        <button onClick={() => runSim(scheme, numVendors, numTenders, noiseLevel, department)}
          disabled={loading}
          className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-bold
                     bg-indigo-600 hover:bg-indigo-500 text-white shadow-lg shadow-indigo-500/20
                     transition-all hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 flex-shrink-0">
          {loading
            ? <><div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" /> Simulating…</>
            : <><Play size={16} className="fill-white" /> Execute Simulation</>}
        </button>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* ── Left: Config Panel ────────────────────────────────────────────── */}
        <div className="space-y-4">
          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl
                          border border-surface-200 dark:border-navy-800 p-5 shadow-sm space-y-5">
            <div className="flex items-center gap-2 pb-3 border-b border-surface-200 dark:border-navy-800">
              <Sliders size={16} className="text-indigo-500" />
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Cartel Scheme &amp; Parameters
              </h3>
            </div>

            {/* Preset selector */}
            <div className="pb-4 border-b border-surface-200 dark:border-navy-800">
              <label className="text-xs font-bold text-surface-700 dark:text-navy-300 block mb-1.5">
                Pre-Configured Scenario:
              </label>
              <select value={selectedPreset} onChange={e => applyPreset(e.target.value)}
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border
                           border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold">
                {PRESET_SCENARIOS.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>

            {/* Department */}
            <div className="pb-4 border-b border-surface-200 dark:border-navy-800">
              <label className="text-xs font-bold text-surface-700 dark:text-navy-300 block mb-1.5">
                Target Department:
              </label>
              <select value={department} onChange={e => setDepartment(e.target.value)}
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border
                           border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold">
                {DEPARTMENTS.map(d => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>

            {/* Scheme selection */}
            <div className="space-y-2">
              <label className="text-xs font-bold text-surface-700 dark:text-navy-300 block">
                Collusion Topology:
              </label>
              {SCHEMES.map(s => (
                <div key={s.id} onClick={() => setScheme(s.id)}
                  className={`p-3 rounded-xl border cursor-pointer transition-all ${
                    scheme === s.id
                      ? "bg-indigo-500/10 border-indigo-500/50 shadow-sm"
                      : "bg-surface-200/40 dark:bg-navy-950/40 border-transparent hover:border-surface-300 dark:hover:border-navy-700"
                  }`}>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-surface-900 dark:text-white">{s.name}</span>
                    <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded bg-surface-200 dark:bg-navy-800 ${s.color}`}>
                      {s.badge}
                    </span>
                  </div>
                  <p className="text-[11px] text-surface-500 dark:text-navy-400 mt-1 leading-snug">
                    {s.description}
                  </p>
                </div>
              ))}
            </div>

            {/* Sliders — each triggers live re-run */}
            <div className="space-y-5 pt-3 border-t border-surface-200 dark:border-navy-800">

              {/* Vendors */}
              <div>
                <div className="flex justify-between text-xs font-semibold text-surface-700 dark:text-navy-300 mb-2">
                  <span>Cartel Vendors:</span>
                  <motion.span key={numVendors}
                    initial={{ scale: 1.25, color: "#6366f1" }}
                    animate={{ scale: 1, color: "#6366f1" }}
                    transition={{ duration: 0.2 }}
                    className="font-bold text-indigo-500">
                    {numVendors} conspirators
                  </motion.span>
                </div>
                <input type="range" min="2" max="8" value={numVendors}
                  onChange={e => { setNumVendors(Number(e.target.value)); setSelectedPreset("custom"); }}
                  className="w-full accent-indigo-500 cursor-pointer h-2" />
                <div className="flex justify-between text-[9px] text-surface-400 mt-0.5">
                  <span>2 min</span><span>8 max</span>
                </div>
              </div>

              {/* Tenders */}
              <div>
                <div className="flex justify-between text-xs font-semibold text-surface-700 dark:text-navy-300 mb-2">
                  <span>Procurement Rounds:</span>
                  <motion.span key={numTenders}
                    initial={{ scale: 1.25, color: "#6366f1" }}
                    animate={{ scale: 1, color: "#6366f1" }}
                    transition={{ duration: 0.2 }}
                    className="font-bold text-indigo-500">
                    {numTenders} tenders
                  </motion.span>
                </div>
                <input type="range" min="3" max="16" value={numTenders}
                  onChange={e => { setNumTenders(Number(e.target.value)); setSelectedPreset("custom"); }}
                  className="w-full accent-indigo-500 cursor-pointer h-2" />
                <div className="flex justify-between text-[9px] text-surface-400 mt-0.5">
                  <span>3 min</span><span>16 max</span>
                </div>
              </div>

              {/* Noise */}
              <div>
                <div className="flex justify-between text-xs font-semibold text-surface-700 dark:text-navy-300 mb-2">
                  <span>Decoy Noise Injection (η):</span>
                  <motion.span key={Math.round(noiseLevel * 100)}
                    initial={{ scale: 1.25, color: "#ec4899" }}
                    animate={{ scale: 1, color: "#ec4899" }}
                    transition={{ duration: 0.2 }}
                    className="font-bold text-pink-500">
                    {Math.round(noiseLevel * 100)}% decoys
                  </motion.span>
                </div>
                <input type="range" min="0" max="0.50" step="0.05" value={noiseLevel}
                  onChange={e => { setNoiseLevel(Number(e.target.value)); setSelectedPreset("custom"); }}
                  className="w-full accent-pink-500 cursor-pointer h-2" />
                <div className="flex justify-between text-[9px] text-surface-400 mt-0.5">
                  <span>0% (pure signal)</span><span>50% (max noise)</span>
                </div>
                <p className="text-[10px] text-surface-400 dark:text-navy-500 mt-1">
                  Higher noise = more legitimate-looking bids injected to evade detection.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* ── Right: Results ───────────────────────────────────────────────── */}
        <div className="lg:col-span-2 space-y-5">
          {loading && !result && (
            <LoadingSpinner message="Running adversarial simulation…" />
          )}

          {result && (
            <>
              {/* KPIs */}
              <div className="grid grid-cols-3 gap-4">
                {[
                  {
                    label: "Detector Sensitivity",
                    value: `${result.sensitivity_pct}%`,
                    sub: `${result.total_detected}/${result.total_simulated} caught`,
                    color: result.sensitivity_pct >= 85 ? "text-emerald-500" : result.sensitivity_pct >= 60 ? "text-amber-500" : "text-red-500",
                    badge: result.sensitivity_pct >= 85 ? "CALIBRATED ✓" : "DEGRADED",
                    badgeCls: result.sensitivity_pct >= 85 ? "bg-emerald-500/20 text-emerald-500 border-emerald-500/30" : "bg-red-500/20 text-red-500 border-red-500/30",
                  },
                  {
                    label: "Evasion Resistance",
                    value: `${100 - result.noise_level_pct}%`,
                    sub: `at ${result.noise_level_pct}% injected noise`,
                    color: "text-indigo-500",
                    badge: "MULTI-MODAL",
                    badgeCls: "bg-indigo-500/20 text-indigo-500 border-indigo-500/30",
                  },
                  {
                    label: "Scheme Detected",
                    value: result.scheme_name,
                    sub: `${result.num_vendors} vendors · ${result.num_tenders} rounds`,
                    color: "text-purple-500",
                    badge: "XGBoost",
                    badgeCls: "bg-purple-500/20 text-purple-500 border-purple-500/30",
                  },
                ].map((k, i) => (
                  <motion.div key={k.label}
                    initial={{ opacity:0, y:8 }} animate={{ opacity:1, y:0 }} transition={{ delay: i*0.06 }}
                    className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md p-4 rounded-2xl
                               border border-surface-200 dark:border-navy-800 shadow-sm">
                    <span className="text-[10px] uppercase font-bold text-surface-400 dark:text-navy-500 block">{k.label}</span>
                    <div className="flex items-baseline gap-2 mt-1 flex-wrap">
                      <span className={`text-xl font-black ${k.color}`}>{k.value}</span>
                    </div>
                    <p className="text-[10px] text-surface-500 dark:text-navy-400 mt-0.5">{k.sub}</p>
                    <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border mt-1.5 inline-block ${k.badgeCls}`}>
                      {k.badge}
                    </span>
                  </motion.div>
                ))}
              </div>

              {/* Degradation curve */}
              <motion.div
                key={`${scheme}-${numVendors}-${numTenders}-${noiseLevel}`}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.35 }}
                className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md p-5 rounded-2xl
                           border border-surface-200 dark:border-navy-800 shadow-sm">
                <div className="flex items-center justify-between pb-3 mb-3 border-b border-surface-200 dark:border-navy-800">
                  <div className="flex items-center gap-2">
                    <BarChart3 size={16} className="text-indigo-500" />
                    <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                      Adversarial Sensitivity Degradation Curve
                    </h3>
                  </div>
                  <span className="text-[10px] text-surface-400">ROC-AUC &amp; Recall vs Noise (η)</span>
                </div>

                <div className="h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={result.degradation_curve} margin={{ top: 4, right: 16, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                      <XAxis dataKey="noise_level" unit="%" stroke="#94a3b8" fontSize={11} tickLine={false} />
                      <YAxis domain={[50, 100]} unit="%" stroke="#94a3b8" fontSize={11} tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={{ backgroundColor:"#0f172a", borderColor:"#334155", borderRadius:"10px", fontSize:"12px" }} />
                      <Legend wrapperStyle={{ fontSize:"11px" }} />
                      <Line type="monotone" dataKey="recall"  name="Recall / Detection"
                        stroke="#10b981" strokeWidth={2.5} dot={{ r: 4 }} activeDot={{ r: 6 }}
                        animationDuration={600} />
                      <Line type="monotone" dataKey="roc_auc" name="ROC-AUC"
                        stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} activeDot={{ r: 6 }}
                        animationDuration={600} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                {/* Interpretation note */}
                <p className="text-[10px] text-surface-400 dark:text-navy-500 mt-2">
                  <span className="text-indigo-400 font-semibold">How to read:</span> As noise (η) increases,
                  detection rate drops. Higher vendor count accelerates degradation. The curve updates
                  live with every slider change.
                </p>
              </motion.div>

              {/* Generated tenders feed */}
              <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md p-5 rounded-2xl
                              border border-surface-200 dark:border-navy-800 shadow-sm">
                <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800 mb-3">
                  <div className="flex items-center gap-2">
                    <Terminal size={16} className="text-indigo-500" />
                    <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                      Generated Cartel Tenders ({result.tenders.length})
                    </h3>
                  </div>
                  <span className="text-[10px] font-mono text-surface-400">Live Scoring Inspection</span>
                </div>

                <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                  {result.tenders.map((t, i) => (
                    <motion.div key={t.tender_id}
                      initial={{ opacity:0, x:8 }} animate={{ opacity:1, x:0 }} transition={{ delay: i*0.04 }}
                      className={`p-3 rounded-xl flex items-center justify-between gap-3 text-xs border ${
                        t.status === "FLAGGED_CRITICAL" ? "bg-red-500/8 border-red-400/30"
                        : t.status === "FLAGGED_HIGH"   ? "bg-amber-500/8 border-amber-400/30"
                        : "bg-surface-200/40 dark:bg-navy-950/40 border-surface-200 dark:border-navy-800"
                      }`}>
                      <div className="min-w-0">
                        <span className="font-bold text-surface-900 dark:text-white truncate block">{t.title}</span>
                        <span className="text-[11px] text-surface-500 dark:text-navy-400">
                          Winner: <b className="text-surface-700 dark:text-navy-200">{t.winning_vendor}</b>
                          &nbsp;·&nbsp;${t.winning_amount.toLocaleString()}
                          &nbsp;·&nbsp;{t.bids_count} bids
                        </span>
                      </div>
                      <div className="flex items-center gap-2 flex-shrink-0">
                        <span className="text-xs font-bold px-2 py-0.5 rounded font-mono bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
                          {t.composite_score.toFixed(1)}
                        </span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-black ${
                          t.status === "FLAGGED_CRITICAL" ? "bg-red-500 text-white"
                          : t.status === "FLAGGED_HIGH"   ? "bg-amber-500 text-white"
                          : "bg-emerald-500 text-white"
                        }`}>
                          {t.status}
                        </span>
                      </div>
                    </motion.div>
                  ))}
                </div>
              </div>
            </>
          )}

          {!loading && !result && (
            <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border
                            border-surface-200 dark:border-navy-800 p-12 text-center flex flex-col
                            items-center justify-center shadow-sm">
              <Cpu size={44} className="text-indigo-400/60 mb-3 animate-pulse" />
              <h3 className="text-base font-bold text-surface-900 dark:text-white">Workbench Ready</h3>
              <p className="text-xs text-surface-500 dark:text-navy-400 max-w-sm mt-1 mb-4">
                Select a scheme and adjust the sliders — the simulation runs automatically.
              </p>
              <button onClick={() => runSim(scheme, numVendors, numTenders, noiseLevel, department)}
                className="px-5 py-2 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white transition-all">
                Run Now
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
