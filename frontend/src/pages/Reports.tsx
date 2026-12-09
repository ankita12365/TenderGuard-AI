/**
 * Forensic Reports Page — Real Statutory Audit Dossier Generator
 * Lists scored tenders from the live database and generates SHA-256 sealed PDFs.
 */
import { useEffect, useMemo, useState } from "react";
import { FileText, Download, Calendar, Building2, Search, ShieldAlert, Scale, X } from "lucide-react";
import toast from "react-hot-toast";
import { downloadTenderPdfReport, fetchComparativeReport, fetchTenders } from "@/services/api";
import type { TenderListItem } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import EmptyState from "@/components/EmptyState";
import RiskBadge from "@/components/RiskBadge";

function riskCat(score01?: number | null): "critical" | "high" | "medium" | "low" {
  const s = score01 === undefined || score01 === null ? 0 : score01 <= 1 ? score01 * 100 : score01;
  if (s >= 76) return "critical";
  if (s >= 51) return "high";
  if (s >= 26) return "medium";
  return "low";
}

export default function Reports() {
  const [tenders, setTenders] = useState<TenderListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [tierFilter, setTierFilter] = useState<string>("all");
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [comparative, setComparative] = useState<any | null>(null);
  const [comparing, setComparing] = useState(false);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id)
        ? prev.filter((x) => x !== id)
        : prev.length >= 6
          ? (toast.error("Select up to 6 tenders for a comparative report."), prev)
          : [...prev, id]
    );
  };

  const handleGenerateComparative = async () => {
    if (selectedIds.length < 2) return;
    try {
      setComparing(true);
      const data = await fetchComparativeReport(selectedIds);
      setComparative(data);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to build comparative report");
    } finally {
      setComparing(false);
    }
  };

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchTenders(0, 200);
      setTenders(data.filter((t) => t.risk_score !== null && t.risk_score !== undefined));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load scored tenders");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = useMemo(() => {
    return tenders
      .filter((t) => {
        const cat = riskCat(t.risk_score);
        if (tierFilter !== "all" && cat !== tierFilter) return false;
        if (search.trim()) {
          const q = search.toLowerCase();
          return (
            t.title.toLowerCase().includes(q) ||
            (t.department || "").toLowerCase().includes(q) ||
            String(t.id).includes(q)
          );
        }
        return true;
      })
      .sort((a, b) => (b.risk_score ?? 0) - (a.risk_score ?? 0));
  }, [tenders, search, tierFilter]);

  const handleDownload = async (tenderId: number) => {
    try {
      setDownloadingId(tenderId);
      await downloadTenderPdfReport(tenderId);
      toast.success(`Downloaded Forensic PDF Dossier for Tender #${tenderId}`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to generate PDF report");
    } finally {
      setDownloadingId(null);
    }
  };

  if (loading) return <LoadingSpinner message="Loading scored tenders for report generation…" />;

  return (
    <div className="space-y-6">
      <div className="pb-4 border-b border-surface-200 dark:border-navy-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
            <FileText size={22} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-surface-900 dark:text-white">
              Forensic Reports
            </h1>
            <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
              Generate SHA-256 audit-sealed PDF investigation dossiers from live risk assessments
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {selectedIds.length >= 2 && (
            <button
              onClick={handleGenerateComparative}
              disabled={comparing}
              className="btn-primary text-xs px-3 py-1.5 flex items-center gap-1.5"
            >
              <Scale size={13} />
              {comparing ? "Compiling…" : `Comparative Report (${selectedIds.length})`}
            </button>
          )}
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-surface-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter tenders…"
              className="input pl-8 py-1.5 text-xs w-52"
            />
          </div>
          <select
            value={tierFilter}
            onChange={(e) => setTierFilter(e.target.value)}
            className="input py-1.5 text-xs w-36"
            aria-label="Filter by risk tier"
          >
            <option value="all">All Risk Tiers</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {filtered.length === 0 ? (
        <EmptyState
          title="No Scored Tenders Available"
          description="Score tenders from the Dashboard or Data Import Centre to generate forensic PDF dossiers."
        />
      ) : (
        <div className="space-y-3">
          {filtered.map((t) => {
            const cat = riskCat(t.risk_score);
            const score100 = t.risk_score !== null && t.risk_score !== undefined
              ? (t.risk_score <= 1 ? t.risk_score * 100 : t.risk_score)
              : 0;
            return (
              <div
                key={t.id}
                className="card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:border-indigo-500/40 transition-colors"
              >
                <div className="flex items-start gap-3 flex-1 min-w-0">
                  <input
                    type="checkbox"
                    checked={selectedIds.includes(t.id)}
                    onChange={() => toggleSelect(t.id)}
                    className="mt-1 rounded border-surface-300"
                    title="Select for Comparative Investigation Report"
                  />
                  <div className="space-y-1.5 flex-1 min-w-0">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="text-xs font-mono text-indigo-500 font-semibold">
                      TND-{String(t.id).padStart(5, "0")}
                    </span>
                    <RiskBadge level={cat} score={t.risk_score ?? 0} showScore />
                  </div>
                  <h3 className="text-base font-semibold text-surface-900 dark:text-white truncate">
                    {t.title}
                  </h3>
                  <div className="flex items-center gap-4 text-xs text-surface-500 dark:text-navy-400 flex-wrap">
                    <span className="flex items-center gap-1">
                      <Building2 size={13} />
                      {t.department || "Unspecified Department"}
                    </span>
                    {t.created_at && (
                      <span className="flex items-center gap-1">
                        <Calendar size={13} />
                        {new Date(t.created_at).toLocaleDateString()}
                      </span>
                    )}
                    <span className="flex items-center gap-1">
                      <ShieldAlert size={13} />
                      Score: {score100.toFixed(1)}/100
                    </span>
                    <span className="font-mono text-[11px] text-surface-400">
                      Source: tenders.id={t.id}
                    </span>
                  </div>
                  </div>
                </div>

                <button
                  onClick={() => handleDownload(t.id)}
                  disabled={downloadingId === t.id}
                  className="btn-primary flex items-center gap-2 text-xs px-4 py-2 flex-shrink-0"
                >
                  <Download size={14} />
                  {downloadingId === t.id ? "Generating PDF…" : "Download PDF Dossier"}
                </button>
              </div>
            );
          })}
        </div>
      )}

      {comparative && (
        <div className="card-elevated p-5 space-y-4 border-indigo-500/30">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-surface-900 dark:text-white flex items-center gap-2">
                <Scale size={16} className="text-indigo-500" />
                Comparative Investigation Report ({comparative.tender_count} Tenders)
              </h2>
              <p className="text-xs text-surface-500 dark:text-navy-400">
                Overlapping Vendors: <strong>{comparative.overlapping_vendors?.join(", ") || "None"}</strong> · Flagged Value (Triage): <strong className="font-mono">${Number(comparative.combined_flagged_value_triage || 0).toLocaleString()}</strong>
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => {
                  const blob = new Blob([JSON.stringify(comparative, null, 2)], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = "comparative_investigation_report.json";
                  a.click();
                  URL.revokeObjectURL(url);
                }}
                className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1"
              >
                <Download size={12} /> Export JSON
              </button>
              <button onClick={() => setComparative(null)} className="p-1.5 rounded-lg text-surface-400 hover:text-surface-700">
                <X size={15} />
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-surface-200 dark:border-navy-700 text-left text-surface-500">
                  <th className="py-2 pr-3">Tender</th>
                  <th className="py-2 pr-3">Department</th>
                  <th className="py-2 pr-3">Risk</th>
                  <th className="py-2 pr-3">Winner / Bidders</th>
                  <th className="py-2 pr-3">Source References</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
                {(comparative.tenders || []).map((item: any) => (
                  <tr key={item.tender_id}>
                    <td className="py-2.5 pr-3">
                      <div className="font-mono text-indigo-500 font-bold">{item.reference_number}</div>
                      <div className="font-semibold text-surface-900 dark:text-white">{item.title}</div>
                    </td>
                    <td className="py-2.5 pr-3">{item.department}</td>
                    <td className="py-2.5 pr-3 font-mono font-bold">{item.risk_score ?? "—"} ({item.risk_category})</td>
                    <td className="py-2.5 pr-3">
                      {item.winner_name || "N/A"} ({item.bid_count} bidders)
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[10px] text-surface-500">
                      RA#{item.source_references?.assessment_id ?? "—"} · Bids:[{item.source_references?.bid_ids?.join(",") || "none"}] · Rels:[{item.source_references?.relationship_ids?.join(",") || "none"}] · BOQ:{item.source_references?.boq_item_ids?.length || 0}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="text-[11px] italic text-surface-500 dark:text-navy-400">{comparative.disclaimer}</p>
        </div>
      )}
    </div>
  );
}
