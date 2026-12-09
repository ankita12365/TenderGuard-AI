/**
 * Model Studio — Authentic ML Evaluation, Calibration, Ablation & TreeSHAP Console
 * Displays real measured metrics from /api/v1/score/model-metadata (zero mock slices).
 */
import { useEffect, useState } from "react";
import { Cpu, CheckCircle2, Sliders, BarChart3, Scale, Info, RefreshCw } from "lucide-react";
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Cell,
} from "recharts";
import { fetchModelMetadata, fetchScenarioValidation, fetchEvaluationLab, simulateWhatIfRecalculation } from "@/services/api";
import type { WhatIfRecalculation } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";

const BAR_COLORS = ["#6366f1", "#8b5cf6", "#ec4899", "#f59e0b", "#10b981", "#06b6d4", "#f43f5e"];

export default function ModelStudio() {
  const [meta, setMeta] = useState<any>(null);
  const [scenarioReport, setScenarioReport] = useState<any>(null);
  const [evalLab, setEvalLab] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Real backend What-If simulator state
  const [baseScores, setBaseScores] = useState<Record<string, number>>({
    price_anomaly: 65,
    repeated_winner: 70,
    vendor_relation: 55,
    bid_rotation: 40,
    cover_bidding: 60,
    complementary_bidding: 30,
    collusion_emergence: 45,
  });
  const [addBidders, setAddBidders] = useState(0);
  const [removeConflicted, setRemoveConflicted] = useState(false);
  const [extendDays, setExtendDays] = useState(0);
  const [whatIfResult, setWhatIfResult] = useState<WhatIfRecalculation | null>(null);

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const [data, scRep, labRep] = await Promise.all([
        fetchModelMetadata(),
        fetchScenarioValidation().catch(() => null),
        fetchEvaluationLab().catch(() => null),
      ]);
      setMeta(data);
      setScenarioReport(scRep);
      setEvalLab(labRep);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load model metadata");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      simulateWhatIfRecalculation(baseScores, {
        add_independent_bidders: addBidders,
        remove_conflicted_vendors: removeConflicted,
        extend_notice_days: extendDays,
      })
        .then(setWhatIfResult)
        .catch(() => {});
    }, 250);
    return () => clearTimeout(t);
  }, [baseScores, addBidders, removeConflicted, extendDays]);

  if (loading) return <LoadingSpinner message="Loading calibrated model metrics…" />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!meta) return null;

  const xgb = meta.metrics?.xgboost || meta.metrics || {};
  const lr = meta.metrics?.logistic_regression || {};
  const rf = meta.metrics?.random_forest || {};
  const cm = xgb.confusion_matrix || {};
  const shapMap: Record<string, number> = meta.shap_mean_abs || {};
  const xgbImp: Record<string, number> = meta.feature_importance_xgb || meta.feature_importance || {};
  const ablation: Record<string, any> = meta.ablation_study || meta.ablation_auc_without_feature || {};
  const cal = meta.calibration || {};
  const prov = meta.dataset_provenance || {};

  const shapChartData = Object.entries(Object.keys(shapMap).length ? shapMap : xgbImp).map(([k, v]) => ({
    feature: k.replace(/_/g, " "),
    value: Number(v),
  }));

  const modelComparison = [
    { name: "Logistic Regression", ...lr },
    { name: "Random Forest", ...rf },
    { name: "XGBoost (Calibrated)", ...xgb },
  ];

  return (
    <div className="space-y-6">
      <div className="pb-4 border-b border-surface-200 dark:border-navy-800 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
            <Cpu size={22} />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl font-bold text-surface-900 dark:text-white">Model Studio</h1>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
                {meta.model_version}
              </span>
            </div>
            <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
              Measured evaluation results ({meta.split_strategy || "chronological split"}) · {meta.total_records?.toLocaleString()} procurement records
            </p>
          </div>
        </div>

        <button onClick={load} className="btn-secondary flex items-center gap-1.5 text-xs px-3 py-2 self-start">
          <RefreshCw size={13} /> Refresh Metadata
        </button>
      </div>

      {/* Leakage Fix & Provenance Note */}
      <div className="p-4 rounded-xl bg-emerald-500/5 border border-emerald-500/20 flex items-start gap-3 text-xs text-surface-700 dark:text-navy-200">
        <CheckCircle2 size={18} className="text-emerald-500 flex-shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-semibold text-surface-900 dark:text-white">
            Leakage-Free Time-Aware Pipeline &amp; Validation Calibration
          </p>
          <p>{meta.leakage_fix}</p>
          {prov.real_clean_records !== undefined && (
            <p className="text-surface-500 dark:text-navy-400">
              Dataset split: Train {meta.split?.train?.toLocaleString()} · Validation {meta.split?.val?.toLocaleString()} · Test {meta.split?.test?.toLocaleString()} | Real clean baseline: {prov.real_clean_records?.toLocaleString()} · Synthetic anomaly scenarios: {prov.synthetic_anomaly_records?.toLocaleString()}
            </p>
          )}
        </div>
      </div>

      {/* Primary KPI Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        {[
          { label: "ROC-AUC", value: (xgb.roc_auc ?? 0).toFixed(4) },
          { label: "PR-AUC", value: (xgb.pr_auc ?? 0).toFixed(4) },
          { label: "Precision", value: (xgb.precision ?? 0).toFixed(4) },
          { label: "Recall", value: (xgb.recall ?? 0).toFixed(4) },
          { label: "F1 Score", value: (xgb.f1_score ?? 0).toFixed(4) },
          { label: "Brier (Calibrated)", value: (cal.test_brier_after_calibration ?? xgb.brier_score ?? 0).toFixed(4) },
        ].map((kpi) => (
          <div key={kpi.label} className="card p-4">
            <p className="text-xs text-surface-500 dark:text-navy-400">{kpi.label}</p>
            <p className="text-2xl font-extrabold text-surface-900 dark:text-white mt-1 font-mono">{kpi.value}</p>
          </div>
        ))}
      </div>

      {/* Model Comparison Table + Confusion Matrix */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card p-6 lg:col-span-2 space-y-4">
          <div className="flex items-center gap-2">
            <Scale size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">Model Benchmark (Identical Held-Out Test Set)</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-surface-200 dark:border-navy-700 text-left text-surface-500">
                  <th className="py-2 pr-3">Model</th>
                  <th className="py-2 px-2">Accuracy</th>
                  <th className="py-2 px-2">Precision</th>
                  <th className="py-2 px-2">Recall</th>
                  <th className="py-2 px-2">F1</th>
                  <th className="py-2 px-2">ROC-AUC</th>
                  <th className="py-2 pl-2">PR-AUC</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
                {modelComparison.map((m) => (
                  <tr key={m.name}>
                    <td className="py-2.5 pr-3 font-semibold text-surface-900 dark:text-white">{m.name}</td>
                    <td className="py-2.5 px-2 font-mono">{m.accuracy !== undefined ? `${(m.accuracy * 100).toFixed(2)}%` : "—"}</td>
                    <td className="py-2.5 px-2 font-mono">{m.precision?.toFixed?.(4) ?? "—"}</td>
                    <td className="py-2.5 px-2 font-mono">{m.recall?.toFixed?.(4) ?? "—"}</td>
                    <td className="py-2.5 px-2 font-mono">{m.f1_score?.toFixed?.(4) ?? "—"}</td>
                    <td className="py-2.5 px-2 font-mono font-bold text-indigo-500">{m.roc_auc?.toFixed?.(4) ?? "—"}</td>
                    <td className="py-2.5 pl-2 font-mono">{m.pr_auc?.toFixed?.(4) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {cal.method && (
            <p className="text-xs text-surface-500 dark:text-navy-400">
              Validation Calibration ({cal.method}): Test Brier improved{" "}
              <span className="font-mono font-semibold">{cal.test_brier_before_calibration}</span> →{" "}
              <span className="font-mono font-semibold text-emerald-500">{cal.test_brier_after_calibration}</span>
              {cal.test_ece_after !== undefined && (
                <>
                  {" "}· ECE{" "}
                  <span className="font-mono font-semibold">{cal.test_ece_before}</span> →{" "}
                  <span className="font-mono font-semibold text-emerald-500">{cal.test_ece_after}</span>
                </>
              )}
              {meta.threshold_analysis?.val_f1_optimal_threshold !== undefined && (
                <>
                  {" "}· Val F1-optimal threshold:{" "}
                  <span className="font-mono font-semibold">{meta.threshold_analysis.val_f1_optimal_threshold}</span>
                </>
              )}
            </p>
          )}
        </div>

        {/* Confusion Matrix */}
        <div className="card p-6 space-y-4">
          <h2 className="text-base font-bold text-surface-900 dark:text-white">Test Confusion Matrix</h2>
          <div className="grid grid-cols-2 gap-3 text-center">
            <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
              <p className="text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">True Negatives</p>
              <p className="text-xl font-bold font-mono mt-1">{cm.TN ?? 0}</p>
            </div>
            <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20">
              <p className="text-[11px] text-amber-600 dark:text-amber-400 font-semibold">False Positives</p>
              <p className="text-xl font-bold font-mono mt-1">{cm.FP ?? 0}</p>
            </div>
            <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20">
              <p className="text-[11px] text-red-600 dark:text-red-400 font-semibold">False Negatives</p>
              <p className="text-xl font-bold font-mono mt-1">{cm.FN ?? 0}</p>
            </div>
            <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20">
              <p className="text-[11px] text-indigo-600 dark:text-indigo-400 font-semibold">True Positives</p>
              <p className="text-xl font-bold font-mono mt-1">{cm.TP ?? 0}</p>
            </div>
          </div>
          {xgb.cv_auc_mean !== undefined && (
            <p className="text-xs text-surface-500 dark:text-navy-400">
              5-Fold CV: ROC-AUC <span className="font-mono font-semibold">{xgb.cv_auc_mean} ± {xgb.cv_auc_std}</span> · F1 <span className="font-mono font-semibold">{xgb.cv_f1_mean} ± {xgb.cv_f1_std}</span>
            </p>
          )}
        </div>
      </div>

      {/* TreeSHAP Importance & Ablation Study */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <BarChart3 size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">
              {Object.keys(shapMap).length ? "Global TreeSHAP Mean |φ| Importance" : "XGBoost Feature Importance"}
            </h2>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={shapChartData} layout="vertical" margin={{ left: 20, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="feature" width={140} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="value" radius={[0, 6, 6, 0]}>
                  {shapChartData.map((_, i) => (
                    <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Info size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">Leave-One-Out Ablation Study</h2>
          </div>
          <div className="space-y-2 text-xs">
            {Object.entries(ablation).map(([feat, val]) => {
              const aucVal = typeof val === "object" ? val.roc_auc : val;
              const prVal = typeof val === "object" ? val.pr_auc : undefined;
              return (
                <div key={feat} className="flex items-center justify-between p-2.5 rounded-lg bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                  <span className="font-mono text-surface-800 dark:text-navy-200">Without {feat}</span>
                  <div className="flex items-center gap-3 font-mono">
                    <span>ROC-AUC: <strong>{Number(aucVal).toFixed(4)}</strong></span>
                    {prVal !== undefined && <span>PR-AUC: <strong>{Number(prVal).toFixed(4)}</strong></span>}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Scenario Validation (10 Demo Workbooks) */}
      {scenarioReport && Array.isArray(scenarioReport.scenarios) && (
        <div className="card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2 size={18} className="text-emerald-500" />
              <h2 className="text-base font-bold text-surface-900 dark:text-white">
                Demo Scenario Validation ({scenarioReport.passed_scenarios}/{scenarioReport.total_scenarios} Passed)
              </h2>
            </div>
            <span className="text-xs font-mono text-surface-500">
              Isolated DB Ingest + Live Scoring · Generated {scenarioReport.generated_at ? new Date(scenarioReport.generated_at).toLocaleString() : "recently"}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-surface-200 dark:border-navy-700 text-left text-surface-500">
                  <th className="py-2 pr-3">Scenario Workbook</th>
                  <th className="py-2 px-2">Status</th>
                  <th className="py-2 px-2">Expected Risk</th>
                  <th className="py-2 px-2">Actual Risk</th>
                  <th className="py-2 px-2">Score</th>
                  <th className="py-2 pl-2">Expected vs Actual Signals</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
                {scenarioReport.scenarios.map((s: any) => (
                  <tr key={s.file}>
                    <td className="py-2 pr-3 font-mono font-semibold text-surface-900 dark:text-white">{s.file}</td>
                    <td className="py-2 px-2">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${s.passed ? "bg-emerald-500/15 text-emerald-500" : "bg-red-500/15 text-red-500"}`}>
                        {s.passed ? "PASS" : "FAIL"}
                      </span>
                    </td>
                    <td className="py-2 px-2 font-mono">{s.expected_risk}</td>
                    <td className="py-2 px-2 font-mono font-semibold">{s.actual_risk}</td>
                    <td className="py-2 px-2 font-mono">{s.composite_score !== undefined && s.composite_score !== null ? Number(s.composite_score).toFixed(1) : "—"}</td>
                    <td className="py-2 pl-2 text-surface-600 dark:text-navy-300">
                      <span className="font-mono">{(s.expected_signals || []).join(", ") || "none"}</span>
                      {" → "}
                      <span className="font-mono text-indigo-500">{(s.actual_signals || []).join(", ") || "none"}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Advanced Evaluation Laboratory (300 Challenging Scenarios - Feature 7) */}
      {evalLab && Array.isArray(evalLab.categories) && (
        <div className="card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Scale size={18} className="text-indigo-500" />
              <h2 className="text-base font-bold text-surface-900 dark:text-white">
                Advanced Evaluation Laboratory ({evalLab.total_passed}/{evalLab.total_scenarios} Passed · Synthetic Stress Test)
              </h2>
            </div>
            {evalLab.classification_summary && (
              <span className="text-xs font-mono text-emerald-500 font-semibold">
                Prec {evalLab.classification_summary.precision} · Rec {evalLab.classification_summary.recall} · F1 {evalLab.classification_summary.f1_score} · FPR {evalLab.classification_summary.false_positive_rate}
              </span>
            )}
          </div>
          <p className="text-xs text-surface-500 dark:text-navy-400">
            {evalLab.note} (Seed: {evalLab.seed} · Total latency: {evalLab.total_elapsed_ms} ms)
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-surface-200 dark:border-navy-700 text-left text-surface-500">
                  <th className="py-2 pr-3">Edge-Case Category</th>
                  <th className="py-2 px-2">Purpose</th>
                  <th className="py-2 px-2">Passed</th>
                  <th className="py-2 px-2">TP / TN / FP / FN</th>
                  <th className="py-2 pl-2">Time (ms)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
                {evalLab.categories.map((c: any) => (
                  <tr key={c.category}>
                    <td className="py-2 pr-3 font-mono font-semibold text-surface-900 dark:text-white">{c.category}</td>
                    <td className="py-2 px-2 text-surface-600 dark:text-navy-300">{c.purpose}</td>
                    <td className="py-2 px-2 font-mono font-bold text-emerald-500">{c.passed}/{c.scenarios_run}</td>
                    <td className="py-2 px-2 font-mono">{c.TP} / {c.TN} / {c.FP} / {c.FN}</td>
                    <td className="py-2 pl-2 font-mono">{c.elapsed_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Live Backend What-If Sandbox */}
      <div className="card p-6 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <Sliders size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">Live Counterfactual What-If Recalculation</h2>
          </div>
          {whatIfResult && (
            <div className="flex items-center gap-3 text-xs">
              <span>Original: <strong className="font-mono">{whatIfResult.original_composite.toFixed(1)}</strong></span>
              <span>Simulated: <strong className="font-mono text-indigo-500">{whatIfResult.simulated_composite.toFixed(1)}</strong></span>
              <span className={`px-2 py-0.5 rounded-full font-semibold ${whatIfResult.is_compliant ? "bg-emerald-500/15 text-emerald-500" : "bg-amber-500/15 text-amber-500"}`}>
                {whatIfResult.simulated_category.toUpperCase()}
              </span>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            <label className="font-semibold block mb-1">Add Independent Bidders: {addBidders}</label>
            <input type="range" min={0} max={5} value={addBidders} onChange={(e) => setAddBidders(Number(e.target.value))} className="w-full" />
          </div>
          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            <label className="font-semibold block mb-1">Extend Notice Window: {extendDays} days</label>
            <input type="range" min={0} max={30} step={7} value={extendDays} onChange={(e) => setExtendDays(Number(e.target.value))} className="w-full" />
          </div>
          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 flex items-center gap-2">
            <input id="rem-conf" type="checkbox" checked={removeConflicted} onChange={(e) => setRemoveConflicted(e.target.checked)} />
            <label htmlFor="rem-conf" className="font-semibold cursor-pointer">Disqualify Conflicted Bidders</label>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 text-xs">
          {Object.entries(baseScores).map(([k, v]) => (
            <div key={k} className="p-2.5 rounded-lg bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700">
              <label className="block truncate font-medium mb-1">{k.replace(/_/g, " ")}: {v}</label>
              <input
                type="range" min={0} max={100} value={v}
                onChange={(e) => setBaseScores((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
                className="w-full"
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
