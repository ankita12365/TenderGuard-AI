/**
 * Forensic Reports Page — Real Statutory Audit Dossier Generator
 * Lists scored tenders from the live database and generates SHA-256 sealed PDFs.
 */
import { useEffect, useMemo, useState } from "react";
import { FileText, Download, Calendar, Building2, Search, ShieldAlert } from "lucide-react";
import toast from "react-hot-toast";
import { downloadTenderPdfReport, fetchTenders } from "@/services/api";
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

        <div className="flex items-center gap-2">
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
    </div>
  );
}
