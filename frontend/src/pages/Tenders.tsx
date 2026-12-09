import { useEffect, useState, useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search, X, FileText, ChevronLeft, ChevronRight,
  LayoutGrid, ListFilter, Tag, SlidersHorizontal, ArrowUpDown,
  ChevronDown, ChevronUp, Layers, CheckCircle2, Scale,
} from "lucide-react";
import { fetchTenders, compareTendersApi } from "@/services/api";
import toast from "react-hot-toast";
import type { TenderListItem, RiskCategory, TenderStatus } from "@/types";
import RiskBadge from "@/components/RiskBadge";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import EmptyState from "@/components/EmptyState";
import { rowVariants, staggerContainer, fadeUp } from "@/lib/motion";
import { CATEGORY_META, normalizeCategory } from "@/pages/VendorProfile";

function riskFromScore(s?: number): RiskCategory {
  if (s == null) return "low";
  const v = s * 100;
  if (v >= 76) return "critical";
  if (v >= 51) return "high";
  if (v >= 26) return "medium";
  return "low";
}

const STATUS_LABELS: Record<string, string> = {
  open: "Open", closed: "Closed", awarded: "Awarded", cancelled: "Cancelled",
};

const STATUS_CHIP: Record<string, string> = {
  open:      "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/40",
  awarded:   "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800/40",
  closed:    "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200 dark:border-amber-800/40",
  cancelled: "bg-surface-100 text-surface-500 dark:bg-navy-800 dark:text-navy-400 border border-surface-200 dark:border-navy-700",
};

const ROW_RISK_BG: Record<RiskCategory, string> = {
  low:      "",
  medium:   "",
  high:     "bg-amber-500/5 dark:bg-amber-500/5 hover:bg-amber-500/10 dark:hover:bg-amber-500/10",
  critical: "bg-rose-500/10 dark:bg-rose-500/10 hover:bg-rose-500/15 dark:hover:bg-rose-500/15",
};

const PER_PAGE = 15;

export default function Tenders() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [tenders, setTenders] = useState<TenderListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState<string | null>(null);

  const [search,     setSearch]     = useState(searchParams.get("q")      ?? "");
  const [filterDept, setFilterDept] = useState(searchParams.get("dept")   ?? "");
  const [filterRisk, setFilterRisk] = useState(searchParams.get("risk")   ?? "");
  const [filterStat, setFilterStat] = useState(searchParams.get("status") ?? "");
  const [filterCat,  setFilterCat]  = useState(searchParams.get("cat")    ?? "");
  const [viewMode,   setViewMode]   = useState<"table" | "grouped">("table");
  const [sortBy,     setSortBy]     = useState<"category" | "risk" | "value" | "date" | "status">("risk");
  const [sortOrder,  setSortOrder]  = useState<"asc" | "desc">("desc");
  const [collapsedCats, setCollapsedCats] = useState<Record<string, boolean>>({});
  const [page, setPage] = useState(0);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [compareData, setCompareData] = useState<any | null>(null);
  const [comparing, setComparing] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [minVal, setMinVal] = useState("");
  const [maxVal, setMaxVal] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [scoredOnly, setScoredOnly] = useState(false);

  const toggleCompareId = (id: number) => {
    setCompareIds((prev) =>
      prev.includes(id)
        ? prev.filter((x) => x !== id)
        : prev.length >= 4
          ? (toast.error("Select up to 4 tenders to compare."), prev)
          : [...prev, id]
    );
  };

  const runComparison = async () => {
    if (compareIds.length < 2) return;
    setComparing(true);
    try {
      const res = await compareTendersApi(compareIds);
      setCompareData(res);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Comparison failed.");
    } finally {
      setComparing(false);
    }
  };

  const load = () => {
    setLoading(true); setError(null);
    fetchTenders(0, 200)
      .then(setTenders)
      .catch(e => setError(e instanceof Error ? e.message : "Failed to load tenders."))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  useEffect(() => {
    const p: Record<string, string> = {};
    if (search)     p.q      = search;
    if (filterDept) p.dept   = filterDept;
    if (filterRisk) p.risk   = filterRisk;
    if (filterStat) p.status = filterStat;
    if (filterCat)  p.cat    = filterCat;
    setSearchParams(p, { replace: true });
    setPage(0);
  }, [search, filterDept, filterRisk, filterStat, filterCat]);

  const departments = useMemo(() =>
    [...new Set(tenders.map(t => t.department).filter(Boolean) as string[])].sort(),
  [tenders]);

  const riskWeight = (r?: number) => {
    if (r == null) return 0;
    const v = r * 100;
    if (v >= 76) return 4;
    if (v >= 51) return 3;
    if (v >= 26) return 2;
    return 1;
  };

  const filtered = useMemo(() => {
    const res = tenders.filter(t => {
      const catKey = normalizeCategory(t.category, t.title);
      if (search && !t.title.toLowerCase().includes(search.toLowerCase()) &&
          !(t.department ?? "").toLowerCase().includes(search.toLowerCase())) return false;
      if (filterDept && t.department !== filterDept) return false;
      if (filterRisk && riskFromScore(t.risk_score) !== filterRisk) return false;
      if (filterStat && t.status !== filterStat) return false;
      if (filterCat && catKey !== filterCat) return false;
      if (scoredOnly && t.risk_score == null) return false;
      if (minVal && (t.estimated_value ?? 0) < Number(minVal)) return false;
      if (maxVal && (t.estimated_value ?? 0) > Number(maxVal)) return false;
      if (dateFrom && t.created_at && new Date(t.created_at) < new Date(dateFrom)) return false;
      if (dateTo && t.created_at && new Date(t.created_at) > new Date(dateTo + "T23:59:59")) return false;
      return true;
    });

    return [...res].sort((a, b) => {
      const catA = normalizeCategory(a.category, a.title);
      const catB = normalizeCategory(b.category, b.title);
      let diff = 0;
      if (sortBy === "category") {
        diff = catA.localeCompare(catB);
      } else if (sortBy === "risk") {
        diff = riskWeight(a.risk_score) - riskWeight(b.risk_score);
      } else if (sortBy === "value") {
        diff = (a.estimated_value || 0) - (b.estimated_value || 0);
      } else if (sortBy === "date") {
        const da = a.deadline ? new Date(a.deadline).getTime() : 0;
        const db = b.deadline ? new Date(b.deadline).getTime() : 0;
        diff = da - db;
      } else if (sortBy === "status") {
        diff = a.status.localeCompare(b.status);
      }
      return sortOrder === "desc" ? -diff : diff;
    });
  }, [tenders, search, filterDept, filterRisk, filterStat, filterCat, sortBy, sortOrder, minVal, maxVal, dateFrom, dateTo, scoredOnly]);

  const categorizedGroups = useMemo(() => {
    const groups: Record<string, {
      key: string;
      label: string;
      meta: typeof CATEGORY_META[string];
      items: TenderListItem[];
      totalValue: number;
      criticalCount: number;
    }> = {};

    filtered.forEach(t => {
      const catKey = normalizeCategory(t.category, t.title);
      if (!groups[catKey]) {
        const meta = CATEGORY_META[catKey] || CATEGORY_META.other;
        groups[catKey] = {
          key: catKey,
          label: meta.label,
          meta,
          items: [],
          totalValue: 0,
          criticalCount: 0,
        };
      }
      groups[catKey].items.push(t);
      groups[catKey].totalValue += t.estimated_value || 0;
      if (riskFromScore(t.risk_score) === "critical" || riskFromScore(t.risk_score) === "high") {
        groups[catKey].criticalCount += 1;
      }
    });

    return groups;
  }, [filtered]);

  const activeCategoryKeys = useMemo(() => {
    return Object.keys(categorizedGroups).sort((a, b) => {
      return categorizedGroups[b].items.length - categorizedGroups[a].items.length;
    });
  }, [categorizedGroups]);

  const pageCount = Math.ceil(filtered.length / PER_PAGE);
  const visible   = filtered.slice(page * PER_PAGE, (page + 1) * PER_PAGE);
  const hasFilters = !!(search || filterDept || filterRisk || filterStat || filterCat);

  // Quick risk counts
  const riskCounts = useMemo(() => {
    const c = { critical: 0, high: 0, medium: 0, low: 0 };
    tenders.forEach(t => {
      const r = riskFromScore(t.risk_score);
      c[r] = (c[r] ?? 0) + 1;
    });
    return c;
  }, [tenders]);

  if (loading) return <LoadingSpinner message="Scanning tender database &amp; risk models…" />;

  return (
    <div className="space-y-6 relative">
      {/* Floating ambient gradients */}
      <div className="absolute -top-10 -right-10 w-96 h-96 bg-indigo-500/10 dark:bg-indigo-500/15 rounded-full blur-3xl pointer-events-none animate-blob" />
      <div className="absolute top-48 -left-10 w-80 h-80 bg-purple-500/10 dark:bg-violet-500/15 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-2000" />
      <div className="absolute -bottom-10 right-1/4 w-72 h-72 bg-blue-500/10 dark:bg-blue-500/10 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-4000" />

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 relative z-10"
      >
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-indigo-500 to-violet-600 flex items-center justify-center text-white shadow-glow-indigo">
              <FileText size={16} />
            </div>
            <h1 className="page-title">Procurement Tender Registry</h1>
          </div>
          <p className="page-subtitle">
            Audited notices, competitive rosters, anomaly detection scores, and fraud flags
          </p>
        </div>

        <div className="flex items-center gap-2">
          {compareIds.length >= 2 && (
            <button
              onClick={runComparison}
              disabled={comparing}
              className="btn-primary text-xs px-3 py-1.5 flex items-center gap-1.5"
            >
              <Scale size={13} />
              {comparing ? "Comparing…" : `Compare Selected (${compareIds.length})`}
            </button>
          )}
          <span className="px-3 py-1.5 rounded-xl bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300 text-xs font-semibold font-data border border-surface-200 dark:border-navy-700">
            {filtered.length.toLocaleString()} of {tenders.length.toLocaleString()} notices
          </span>
        </div>
      </motion.div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* Interactive Quick Risk Filter Badges */}
      <motion.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-2 sm:grid-cols-4 gap-3 relative z-10"
      >
        {[
          {
            key: "critical",
            label: "Critical Risk",
            count: riskCounts.critical,
            color: "text-rose-600 dark:text-rose-400",
            bgActive: "bg-rose-500/15 border-rose-500/50 shadow-glow-red",
            bgInactive: "border-surface-200 dark:border-navy-800 hover:border-rose-300 dark:hover:border-rose-800",
            dot: "bg-rose-500 shadow-glow-red",
          },
          {
            key: "high",
            label: "High Risk",
            count: riskCounts.high,
            color: "text-amber-600 dark:text-amber-400",
            bgActive: "bg-amber-500/15 border-amber-500/50 shadow-glow-amber",
            bgInactive: "border-surface-200 dark:border-navy-800 hover:border-amber-300 dark:hover:border-amber-800",
            dot: "bg-amber-500 shadow-glow-amber",
          },
          {
            key: "medium",
            label: "Medium Risk",
            count: riskCounts.medium,
            color: "text-yellow-600 dark:text-yellow-400",
            bgActive: "bg-yellow-500/15 border-yellow-500/50",
            bgInactive: "border-surface-200 dark:border-navy-800 hover:border-yellow-300 dark:hover:border-yellow-800",
            dot: "bg-yellow-500",
          },
          {
            key: "low",
            label: "Low Risk",
            count: riskCounts.low,
            color: "text-emerald-600 dark:text-emerald-400",
            bgActive: "bg-emerald-500/15 border-emerald-500/50 shadow-glow-emerald",
            bgInactive: "border-surface-200 dark:border-navy-800 hover:border-emerald-300 dark:hover:border-emerald-800",
            dot: "bg-emerald-500 shadow-glow-emerald",
          },
        ].map((r, i) => {
          const isSelected = filterRisk === r.key;
          return (
            <motion.button
              key={r.key}
              custom={i}
              variants={fadeUp}
              whileTap={{ scale: 0.97 }}
              onClick={() => setFilterRisk(filterRisk === r.key ? "" : r.key)}
              className={`p-3 rounded-2xl border text-left transition-all duration-200 card-elevated backdrop-blur-md ${
                isSelected ? r.bgActive : r.bgInactive
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-xs font-bold text-surface-600 dark:text-navy-300">
                  <span className={`w-2 h-2 rounded-full ${r.dot}`} />
                  {r.label}
                </span>
                <span className={`text-lg font-black font-data ${r.color}`}>
                  {r.count}
                </span>
              </div>
              <p className="text-[10px] text-surface-400 dark:text-navy-500 mt-1">
                {isSelected ? "Filter active (click to clear)" : "Click to filter list"}
              </p>
            </motion.button>
          );
        })}
      </motion.div>

      {/* Category Sector Tabs */}
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        className="card-elevated p-3 relative z-10 backdrop-blur-md flex flex-col md:flex-row md:items-center justify-between gap-3"
      >
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 md:pb-0 scrollbar-thin flex-1">
          <button
            onClick={() => setFilterCat("")}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 whitespace-nowrap transition-all ${
              filterCat === ""
                ? "bg-indigo-600 text-white shadow-glow-indigo"
                : "bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
            }`}
          >
            <Tag size={12} />
            <span>All Categories</span>
            <span className={`text-[10px] px-1.5 py-0.2 rounded-full font-data ${
              filterCat === "" ? "bg-white/20 text-white" : "bg-surface-200 dark:bg-navy-700 text-surface-600 dark:text-navy-300"
            }`}>
              {tenders.length}
            </span>
          </button>

          {activeCategoryKeys.map(catKey => {
            const grp = categorizedGroups[catKey];
            const Icon = grp.meta.icon;
            const isSelected = filterCat === catKey;
            return (
              <button
                key={catKey}
                onClick={() => setFilterCat(isSelected ? "" : catKey)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 whitespace-nowrap transition-all border ${
                  isSelected
                    ? "bg-indigo-600 text-white border-indigo-600 shadow-glow-indigo"
                    : `bg-surface-100/80 dark:bg-navy-800/80 border-surface-200/60 dark:border-navy-700/60 text-surface-700 dark:text-navy-200 hover:border-indigo-400`
                }`}
              >
                <Icon size={12} style={{ color: isSelected ? "white" : grp.meta.color }} />
                <span>{grp.label}</span>
                <span className={`text-[10px] px-1.5 py-0.2 rounded-full font-data ${
                  isSelected ? "bg-white/20 text-white" : "bg-surface-200 dark:bg-navy-700 text-surface-600 dark:text-navy-300"
                }`}>
                  {grp.items.length}
                </span>
              </button>
            );
          })}
        </div>

        {/* View mode switcher */}
        <div className="inline-flex rounded-xl p-1 bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 flex-shrink-0">
          <button
            onClick={() => setViewMode("table")}
            className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-bold transition-all ${
              viewMode === "table"
                ? "bg-white dark:bg-navy-900 text-indigo-600 dark:text-indigo-400 shadow-sm"
                : "text-surface-500 dark:text-navy-400 hover:text-surface-800 dark:hover:text-navy-200"
            }`}
          >
            <ListFilter size={13} /> Registry Table
          </button>
          <button
            onClick={() => setViewMode("grouped")}
            className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-bold transition-all ${
              viewMode === "grouped"
                ? "bg-white dark:bg-navy-900 text-indigo-600 dark:text-indigo-400 shadow-sm"
                : "text-surface-500 dark:text-navy-400 hover:text-surface-800 dark:hover:text-navy-200"
            }`}
          >
            <LayoutGrid size={13} /> Group by Category
          </button>
        </div>
      </motion.div>

      {/* Filter Bar */}
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        className="card-elevated p-4 relative z-10 backdrop-blur-md"
      >
        <div className="flex flex-wrap gap-3 items-end">
          {/* Search */}
          <div className="flex-1 min-w-[200px]">
            <label className="label flex items-center gap-1.5">
              <Search size={12} /> Search Title or Department
            </label>
            <div className="relative">
              <input
                type="search"
                value={search}
                onChange={e => setSearch(e.target.value)}
                placeholder="e.g. Infrastructure, IT Services, medical..."
                className="input pl-3.5 pr-8 text-sm"
              />
              {search && (
                <button
                  onClick={() => setSearch("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-600"
                >
                  <X size={14} />
                </button>
              )}
            </div>
          </div>

          {/* Department */}
          <div className="min-w-[170px]">
            <label className="label">Department</label>
            <select
              value={filterDept}
              onChange={e => setFilterDept(e.target.value)}
              className="input text-sm"
            >
              <option value="">All Departments</option>
              {departments.map(d => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>

          {/* Risk Dropdown */}
          <div className="min-w-[130px]">
            <label className="label">Risk Level</label>
            <select
              value={filterRisk}
              onChange={e => setFilterRisk(e.target.value)}
              className="input text-sm"
            >
              <option value="">All Risk Levels</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>

          {/* Status Dropdown */}
          <div className="min-w-[130px]">
            <label className="label">Procurement Status</label>
            <select
              value={filterStat}
              onChange={e => setFilterStat(e.target.value)}
              className="input text-sm"
            >
              <option value="">All Statuses</option>
              {(["open","closed","awarded","cancelled"] as TenderStatus[]).map(s => (
                <option key={s} value={s}>{STATUS_LABELS[s]}</option>
              ))}
            </select>
          </div>

          {/* Sorter Selector */}
          <div className="min-w-[140px]">
            <label className="label flex items-center gap-1">
              <SlidersHorizontal size={12} /> Sort Registry
            </label>
            <div className="flex items-center gap-1.5">
              <select
                value={sortBy}
                onChange={e => setSortBy(e.target.value as any)}
                className="input text-sm py-1.5"
              >
                <option value="category">Category (A &rarr; Z)</option>
                <option value="risk">Risk Score</option>
                <option value="value">Budget / Value</option>
                <option value="date">Deadline</option>
                <option value="status">Status</option>
              </select>
              <button
                type="button"
                onClick={() => setSortOrder(prev => prev === "asc" ? "desc" : "asc")}
                title={`Order: ${sortOrder === "asc" ? "Ascending" : "Descending"}`}
                className="p-2 rounded-xl bg-surface-100 dark:bg-navy-800 hover:bg-surface-200 dark:hover:bg-navy-700 text-surface-600 dark:text-navy-300 transition-colors"
              >
                <ArrowUpDown size={14} className={sortOrder === "asc" ? "rotate-180 transition-transform" : "transition-transform"} />
              </button>
              <button
                type="button"
                onClick={() => setShowAdvanced(v => !v)}
                className={`px-2.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                  showAdvanced
                    ? "bg-indigo-600 text-white border-indigo-600"
                    : "bg-surface-100 dark:bg-navy-800 border-surface-200 dark:border-navy-700 text-surface-700 dark:text-navy-200"
                }`}
              >
                Advanced
              </button>
            </div>
          </div>

          {hasFilters && (
            <motion.button
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => { setSearch(""); setFilterDept(""); setFilterRisk(""); setFilterStat(""); setFilterCat(""); setMinVal(""); setMaxVal(""); setDateFrom(""); setDateTo(""); setScoredOnly(false); }}
              className="btn-ghost text-xs h-[40px] flex items-center gap-1.5 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/20"
            >
              <X size={13} /> Reset Filters
            </motion.button>
          )}
        </div>

        {showAdvanced && (
          <div className="mt-3 pt-3 border-t border-surface-200 dark:border-navy-800 grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
            <div>
              <label className="label text-[11px]">Min Value</label>
              <input type="number" value={minVal} onChange={e => setMinVal(e.target.value)} placeholder="0" className="input text-xs py-1.5" />
            </div>
            <div>
              <label className="label text-[11px]">Max Value</label>
              <input type="number" value={maxVal} onChange={e => setMaxVal(e.target.value)} placeholder="Any" className="input text-xs py-1.5" />
            </div>
            <div>
              <label className="label text-[11px]">From Date</label>
              <input type="date" value={dateFrom} onChange={e => setDateFrom(e.target.value)} className="input text-xs py-1.5" />
            </div>
            <div>
              <label className="label text-[11px]">To Date</label>
              <input type="date" value={dateTo} onChange={e => setDateTo(e.target.value)} className="input text-xs py-1.5" />
            </div>
            <div className="flex items-end justify-between gap-2 pb-1">
              <label className="flex items-center gap-1.5 text-xs font-semibold text-surface-700 dark:text-navy-200 cursor-pointer">
                <input type="checkbox" checked={scoredOnly} onChange={e => setScoredOnly(e.target.checked)} className="rounded border-surface-300" />
                Scored only
              </label>
              <button
                type="button"
                onClick={() => { setMinVal(""); setMaxVal(""); setDateFrom(""); setDateTo(""); setScoredOnly(false); }}
                className="text-indigo-500 font-semibold hover:underline"
              >
                Reset
              </button>
            </div>
          </div>
        )}
      </motion.div>

      {/* Table / Category Grouped View Container */}
      <div className="card-elevated overflow-hidden p-0 relative z-10 backdrop-blur-md">
        {filtered.length === 0 ? (
          <EmptyState
            preset="noTenders"
            title="No matching procurement tenders"
            description="Try widening your search terms or clearing current filter selections."
            action={hasFilters ? (
              <button
                onClick={() => { setSearch(""); setFilterDept(""); setFilterRisk(""); setFilterStat(""); setFilterCat(""); }}
                className="btn-secondary text-xs"
              >
                Clear All Filters
              </button>
            ) : undefined}
          />
        ) : viewMode === "grouped" ? (
          /* ── Grouped by Category View ── */
          <div className="divide-y divide-surface-100 dark:divide-navy-700/60 p-4 space-y-4">
            {(filterCat ? [filterCat] : activeCategoryKeys).map(catKey => {
              const grp = categorizedGroups[catKey];
              if (!grp || grp.items.length === 0) return null;
              const Icon = grp.meta.icon;
              const isCollapsed = !!collapsedCats[catKey];

              return (
                <motion.div
                  key={catKey}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="rounded-2xl border border-surface-200/80 dark:border-navy-700/80 overflow-hidden bg-white/70 dark:bg-navy-800/40 backdrop-blur-md shadow-sm"
                >
                  {/* Category Header */}
                  <button
                    onClick={() => setCollapsedCats(prev => ({ ...prev, [catKey]: !prev[catKey] }))}
                    className="w-full px-5 py-4 flex items-center justify-between gap-4 text-left hover:bg-surface-50/70 dark:hover:bg-navy-800/70 transition-colors"
                  >
                    <div className="flex items-center gap-3.5 min-w-0">
                      <div
                        className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 shadow-sm"
                        style={{ backgroundColor: `${grp.meta.color}15`, color: grp.meta.color, border: `1px solid ${grp.meta.color}30` }}
                      >
                        <Icon size={20} />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <h3 className="text-sm font-bold text-surface-900 dark:text-navy-100">
                            {grp.label}
                          </h3>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-surface-100 dark:bg-navy-700 text-surface-600 dark:text-navy-300">
                            {grp.items.length} {grp.items.length === 1 ? "tender" : "tenders"}
                          </span>
                        </div>
                        <p className="text-xs text-surface-400 dark:text-navy-400 mt-0.5 font-data">
                          Cumulative Budget: <span className="font-semibold text-surface-700 dark:text-navy-200">${grp.totalValue.toLocaleString()}</span>
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-4 flex-shrink-0">
                      {grp.criticalCount > 0 && (
                        <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-rose-500/10 text-rose-500 border border-rose-500/20 hidden sm:inline-flex items-center gap-1">
                          {grp.criticalCount} High/Critical Risk
                        </span>
                      )}
                      <div className="p-1.5 rounded-lg bg-surface-100 dark:bg-navy-700 text-surface-500 dark:text-navy-300">
                        {isCollapsed ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
                      </div>
                    </div>
                  </button>

                  {/* Expanded Items Table */}
                  <AnimatePresence>
                    {!isCollapsed && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        transition={{ duration: 0.2 }}
                        className="border-t border-surface-100 dark:border-navy-700/60 overflow-x-auto"
                      >
                        <table className="w-full min-w-[750px]">
                          <thead>
                            <tr className="bg-surface-50/50 dark:bg-navy-900/30">
                              <th className="table-header pl-5 w-14">#</th>
                              <th className="table-header">Tender Notice &amp; Scope</th>
                              <th className="table-header">Procuring Agency</th>
                              <th className="table-header">Budget / Value</th>
                              <th className="table-header">Submission Deadline</th>
                              <th className="table-header text-center">Status</th>
                              <th className="table-header pr-5 text-right">Risk Score</th>
                            </tr>
                          </thead>
                          <tbody>
                            {grp.items.map(t => {
                              const risk = riskFromScore(t.risk_score);
                              return (
                                <tr
                                  key={t.id}
                                  className="hover:bg-indigo-500/5 dark:hover:bg-navy-700/40 transition-colors border-b border-surface-50 dark:border-navy-800/40 last:border-0"
                                >
                                  <td className="table-cell pl-5 font-data text-xs text-surface-400">
                                    {t.id}
                                  </td>
                                  <td className="table-cell max-w-[320px]">
                                    <Link
                                      to={`/tenders/${t.id}`}
                                      className="font-bold text-sm text-surface-900 dark:text-navy-100 hover:text-indigo-600 dark:hover:text-indigo-400 line-clamp-2 transition-colors"
                                      title={t.title}
                                    >
                                      {t.title}
                                    </Link>
                                  </td>
                                  <td className="table-cell text-xs font-medium text-surface-600 dark:text-navy-300">
                                    {t.department ?? "—"}
                                  </td>
                                  <td className="table-cell tabular-nums text-xs font-data font-bold text-surface-700 dark:text-navy-200">
                                    {t.estimated_value != null ? `${t.currency} ${t.estimated_value.toLocaleString()}` : "—"}
                                  </td>
                                  <td className="table-cell text-xs font-data text-surface-500 dark:text-navy-400">
                                    {t.deadline ? new Date(t.deadline).toLocaleDateString("en-GB") : "—"}
                                  </td>
                                  <td className="table-cell text-center">
                                    <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full ${STATUS_CHIP[t.status] ?? STATUS_CHIP.closed}`}>
                                      {STATUS_LABELS[t.status]}
                                    </span>
                                  </td>
                                  <td className="table-cell pr-5 text-right">
                                    <RiskBadge level={risk} score={t.risk_score} showScore />
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </motion.div>
              );
            })}
          </div>
        ) : (
          /* ── Table View with Category Badge Column ── */
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px]">
              <thead>
                <tr>
                  <th className="table-header pl-4 w-10">Cmp</th>
                  <th className="table-header w-14">#</th>
                  <th className="table-header">Category</th>
                  <th className="table-header">Tender Notice &amp; Scope</th>
                  <th className="table-header">Procuring Agency</th>
                  <th className="table-header">Budget / Value</th>
                  <th className="table-header">Submission Deadline</th>
                  <th className="table-header text-center">Status</th>
                  <th className="table-header pr-5 text-right">Risk Score</th>
                </tr>
              </thead>
              <motion.tbody
                key={`${filterRisk}-${filterDept}-${filterCat}-${sortBy}-${sortOrder}-${page}`}
                variants={staggerContainer}
                initial="hidden"
                animate="visible"
              >
                {visible.map((t, i) => {
                  const risk = riskFromScore(t.risk_score);
                  const catKey = normalizeCategory(t.category, t.title);
                  const meta = CATEGORY_META[catKey] || CATEGORY_META.other;
                  const Icon = meta.icon;

                  return (
                    <motion.tr
                      key={t.id}
                      custom={i}
                      variants={rowVariants}
                      className={`hover:bg-indigo-500/5 dark:hover:bg-navy-700/40 transition-colors group ${ROW_RISK_BG[risk]}`}
                    >
                      <td className="table-cell pl-4">
                        <input
                          type="checkbox"
                          checked={compareIds.includes(t.id)}
                          onChange={() => toggleCompareId(t.id)}
                          aria-label={`Select tender ${t.id} to compare`}
                          className="rounded border-surface-300 text-indigo-600 focus:ring-indigo-500"
                        />
                      </td>
                      <td className="table-cell font-data text-xs text-surface-400">
                        {t.id}
                      </td>
                      <td className="table-cell">
                        <span
                          className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border"
                          style={{
                            backgroundColor: `${meta.color}15`,
                            color: meta.color,
                            borderColor: `${meta.color}30`,
                          }}
                        >
                          <Icon size={11} /> {meta.label.split(" ")[0]}
                        </span>
                      </td>
                      <td className="table-cell max-w-[300px]">
                        <Link
                          to={`/tenders/${t.id}`}
                          className="font-bold text-sm text-surface-900 dark:text-navy-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 line-clamp-2 transition-colors"
                          title={t.title}
                        >
                          {t.title}
                        </Link>
                      </td>
                      <td className="table-cell text-xs font-medium text-surface-600 dark:text-navy-300">
                        {t.department ?? "—"}
                      </td>
                      <td className="table-cell tabular-nums text-xs font-data font-bold text-surface-700 dark:text-navy-200">
                        {t.estimated_value != null
                          ? `${t.currency} ${t.estimated_value.toLocaleString()}`
                          : "—"}
                      </td>
                      <td className="table-cell text-xs font-data text-surface-500 dark:text-navy-400">
                        {t.deadline
                          ? new Date(t.deadline).toLocaleDateString("en-GB")
                          : "—"}
                      </td>
                      <td className="table-cell text-center">
                        <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full ${
                          STATUS_CHIP[t.status] ?? STATUS_CHIP.closed
                        }`}>
                          {STATUS_LABELS[t.status]}
                        </span>
                      </td>
                      <td className="table-cell pr-5 text-right">
                        <RiskBadge level={risk} score={t.risk_score} showScore />
                      </td>
                    </motion.tr>
                  );
                })}
              </motion.tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {pageCount > 1 && (
          <div className="flex items-center justify-between px-5 py-3.5 border-t border-surface-100 dark:border-navy-700 bg-surface-50/50 dark:bg-navy-900/50">
            <p className="text-xs text-surface-500 dark:text-navy-400 font-data">
              Showing {page * PER_PAGE + 1}–{Math.min((page + 1) * PER_PAGE, filtered.length)} of {filtered.length.toLocaleString()} tenders
            </p>
            <div className="flex items-center gap-1.5">
              <motion.button
                whileTap={{ scale: 0.94 }}
                onClick={() => setPage(p => Math.max(p - 1, 0))}
                disabled={page === 0}
                className="btn-ghost text-xs px-3 py-1.5 flex items-center gap-1 disabled:opacity-30 rounded-xl"
              >
                <ChevronLeft size={13} /> Prev
              </motion.button>
              {Array.from({ length: Math.min(pageCount, 6) }, (_, i) => (
                <motion.button
                  key={i}
                  whileTap={{ scale: 0.94 }}
                  onClick={() => setPage(i)}
                  className={`w-8 h-8 rounded-xl text-xs font-bold font-data transition-all ${
                    i === page
                      ? "bg-indigo-600 text-white shadow-glow-indigo"
                      : "text-surface-600 dark:text-navy-400 hover:bg-surface-100 dark:hover:bg-navy-700"
                  }`}
                >
                  {i + 1}
                </motion.button>
              ))}
              <motion.button
                whileTap={{ scale: 0.94 }}
                onClick={() => setPage(p => Math.min(p + 1, pageCount - 1))}
                disabled={page >= pageCount - 1}
                className="btn-ghost text-xs px-3 py-1.5 flex items-center gap-1 disabled:opacity-30 rounded-xl"
              >
                Next <ChevronRight size={13} />
              </motion.button>
            </div>
          </div>
        )}
      </div>

      {/* Intelligent Tender Comparison Modal */}
      {compareData && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white dark:bg-navy-900 border border-surface-200 dark:border-navy-700 rounded-2xl max-w-4xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-surface-200 dark:border-navy-800 pb-3">
              <div className="flex items-center gap-2">
                <Scale size={18} className="text-indigo-500" />
                <h2 className="text-base font-bold text-surface-900 dark:text-white">
                  Intelligent Side-by-Side Tender Comparison
                </h2>
              </div>
              <button onClick={() => setCompareData(null)} className="btn-ghost p-1.5 rounded-lg">
                <X size={16} />
              </button>
            </div>

            <div className="p-3.5 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-xs text-indigo-700 dark:text-indigo-300">
              <strong>Investigation Insight:</strong> {compareData.investigation_insight}{" "}
              <span className="font-mono font-semibold">
                (Max TF-IDF Similarity: {(Number(compareData.max_document_similarity || 0) * 100).toFixed(1)}%)
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-surface-200 dark:border-navy-700 text-left text-surface-500">
                    <th className="py-2 pr-3">Metric</th>
                    {compareData.tenders.map((ct: any) => (
                      <th key={ct.tender_id} className="py-2 px-3 font-bold text-surface-900 dark:text-white">
                        #{ct.tender_id} · {ct.title.slice(0, 32)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
                  <tr>
                    <td className="py-2 pr-3 font-semibold text-surface-500">Department</td>
                    {compareData.tenders.map((ct: any) => <td key={ct.tender_id} className="py-2 px-3">{ct.department || "—"}</td>)}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-semibold text-surface-500">Risk Score</td>
                    {compareData.tenders.map((ct: any) => <td key={ct.tender_id} className="py-2 px-3 font-mono font-bold text-indigo-500">{ct.risk_score ?? "Unscored"}/100</td>)}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-semibold text-surface-500">Bidders</td>
                    {compareData.tenders.map((ct: any) => <td key={ct.tender_id} className="py-2 px-3 font-mono">{ct.bidder_count}</td>)}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-semibold text-surface-500">Winner</td>
                    {compareData.tenders.map((ct: any) => <td key={ct.tender_id} className="py-2 px-3">{ct.winner_name || "—"}</td>)}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-semibold text-surface-500">Price Deviation</td>
                    {compareData.tenders.map((ct: any) => <td key={ct.tender_id} className="py-2 px-3 font-mono">{ct.price_deviation_pct != null ? `${ct.price_deviation_pct}%` : "—"}</td>)}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-semibold text-surface-500">Doc Similarity (TF-IDF)</td>
                    {compareData.tenders.map((ct: any) => <td key={ct.tender_id} className="py-2 px-3 font-mono">{(Number(ct.similarity_to_primary || 0) * 100).toFixed(1)}%</td>)}
                  </tr>
                </tbody>
              </table>
            </div>

            {compareData.common_vendors?.length > 0 && (
              <div className="text-xs space-y-1">
                <p className="font-bold text-surface-700 dark:text-navy-200">
                  Overlapping Vendors ({compareData.common_vendors.length})
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {compareData.common_vendors.map((v: any) => (
                    <Link key={v.vendor_id} to={`/vendors/${v.vendor_id}`} className="px-2.5 py-1 rounded-full bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 hover:border-indigo-400">
                      {v.name} ({v.tenders_count} tenders)
                    </Link>
                  ))}
                </div>
              </div>
            )}

            {compareData.shared_relationships?.length > 0 && (
              <div className="text-xs space-y-1">
                <p className="font-bold text-rose-500">
                  Observed Ownership Relationships ({compareData.shared_relationships.length})
                </p>
                <div className="space-y-1">
                  {compareData.shared_relationships.map((r: any) => (
                    <p key={r.relationship_id} className="font-mono text-[11px] bg-rose-500/10 px-2.5 py-1.5 rounded-lg">
                      {r.vendor_a_name} ↔ {r.vendor_b_name} ({r.relationship_type}, conf {r.confidence_score})
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
