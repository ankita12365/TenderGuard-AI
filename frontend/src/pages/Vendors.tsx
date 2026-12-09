import { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search, Building2, TrendingUp, Award,
  ArrowRight, LayoutGrid, Table as TableIcon, X, ShieldAlert,
} from "lucide-react";
import { fetchVendors } from "@/services/api";
import type { VendorSummary } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import EmptyState from "@/components/EmptyState";
import { rowVariants, staggerContainer, fadeUp } from "@/lib/motion";

export default function Vendors() {
  const [vendors, setVendors] = useState<VendorSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState<string | null>(null);
  const [search,  setSearch]  = useState("");
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");

  const [filterRisk, setFilterRisk] = useState<string>("ALL");
  const [filterWinRate, setFilterWinRate] = useState<string>("ALL");
  const [filterOwnership, setFilterOwnership] = useState<string>("ALL");
  const [sortBy, setSortBy] = useState<string>("risk_rank");

  const load = () => {
    setLoading(true); setError(null);
    fetchVendors(0, 200)
      .then(setVendors)
      .catch(e => setError(e instanceof Error ? e.message : "Failed to load."))
      .finally(() => setLoading(false));
  };
  useEffect(load, []);

  const filtered = useMemo(() => {
    const list = vendors.filter(v => {
      if (search) {
        const q = search.toLowerCase();
        if (!v.name.toLowerCase().includes(q) && !v.registration_number.toLowerCase().includes(q)) return false;
      }
      if (filterRisk !== "ALL" && (v.risk_category || "low") !== filterRisk) return false;
      if (filterOwnership !== "ALL" && (v.ownership_status || "unverified") !== filterOwnership) return false;
      if (filterWinRate === "high" && v.win_rate <= 0.5) return false;
      if (filterWinRate === "moderate" && (v.win_rate < 0.2 || v.win_rate > 0.5)) return false;
      if (filterWinRate === "low" && v.win_rate >= 0.2) return false;
      return true;
    });

    return list.sort((a, b) => {
      if (sortBy === "risk_rank") return (a.risk_rank ?? 9999) - (b.risk_rank ?? 9999);
      if (sortBy === "ties") return (b.flagged_ties_count ?? 0) - (a.flagged_ties_count ?? 0);
      if (sortBy === "win_rate") return b.win_rate - a.win_rate;
      if (sortBy === "bids") return b.total_bids - a.total_bids;
      if (sortBy === "name") return a.name.localeCompare(b.name);
      return 0;
    });
  }, [vendors, search, filterRisk, filterOwnership, filterWinRate, sortBy]);

  if (loading) return <LoadingSpinner message="Loading vendor intelligence network…" />;

  const highWinVendors = vendors.filter(v => v.win_rate > 0.5).length;
  const totalBids = vendors.reduce((s, v) => s + v.total_bids, 0);

  return (
    <div className="space-y-7 relative">
      {/* Mixed-color floating background aura */}
      <div className="absolute -top-12 -left-12 w-96 h-96 bg-indigo-500/10 dark:bg-indigo-500/15 rounded-full blur-3xl pointer-events-none animate-blob" />
      <div className="absolute top-24 -right-12 w-80 h-80 bg-violet-500/10 dark:bg-purple-500/15 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-2000" />
      <div className="absolute bottom-10 left-1/3 w-72 h-72 bg-emerald-500/10 dark:bg-emerald-500/10 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-4000" />

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 relative z-10"
      >
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-glow-indigo">
              <Building2 size={16} />
            </div>
            <h1 className="page-title">Vendor Registry &amp; Corporate Network</h1>
          </div>
          <p className="page-subtitle">
            Directory of registered procurement contractors, bid histories, and win frequencies
          </p>
        </div>

        {/* View toggle & count badge */}
        <div className="flex items-center gap-2 self-start sm:self-auto">
          <div className="px-3 py-1.5 rounded-xl bg-indigo-500/10 dark:bg-indigo-500/20 border border-indigo-500/20 text-indigo-600 dark:text-indigo-400 text-xs font-bold font-data">
            {filtered.length} / {vendors.length} vendors
          </div>

          <div className="flex items-center bg-surface-100 dark:bg-navy-800 p-1 rounded-xl border border-surface-200 dark:border-navy-700">
            <button
              onClick={() => setViewMode("grid")}
              className={`p-1.5 rounded-lg transition-all ${
                viewMode === "grid"
                  ? "bg-white dark:bg-navy-700 text-indigo-600 dark:text-indigo-400 shadow-sm"
                  : "text-surface-400 dark:text-navy-400 hover:text-surface-600"
              }`}
              title="Grid View"
            >
              <LayoutGrid size={15} />
            </button>
            <button
              onClick={() => setViewMode("table")}
              className={`p-1.5 rounded-lg transition-all ${
                viewMode === "table"
                  ? "bg-white dark:bg-navy-700 text-indigo-600 dark:text-indigo-400 shadow-sm"
                  : "text-surface-400 dark:text-navy-400 hover:text-surface-600"
              }`}
              title="Table View"
            >
              <TableIcon size={15} />
            </button>
          </div>
        </div>
      </motion.div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* KPI Stats Cards */}
      <motion.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-1 sm:grid-cols-3 gap-4 relative z-10"
      >
        {[
          {
            label: "Total Registered Vendors",
            value: vendors.length,
            sub: "Active contractors in database",
            icon: <Building2 size={18} className="text-indigo-500" />,
            border: "hover:border-indigo-500/50",
            glow: "hover:shadow-glow-indigo",
          },
          {
            label: "High Win Rate Alert (>50%)",
            value: highWinVendors,
            sub: "Potential market concentration",
            icon: <ShieldAlert size={18} className="text-amber-500" />,
            warn: highWinVendors > 0,
            border: "hover:border-amber-500/50",
            glow: "hover:shadow-glow-amber",
          },
          {
            label: "Aggregated Bid Proposals",
            value: totalBids,
            sub: "Submitted across tenders",
            icon: <TrendingUp size={18} className="text-emerald-500" />,
            border: "hover:border-emerald-500/50",
            glow: "hover:shadow-glow-emerald",
          },
        ].map((s, i) => (
          <motion.div
            key={s.label}
            custom={i}
            variants={fadeUp}
            whileHover={{ y: -3, transition: { duration: 0.2 } }}
            className={`card-elevated relative overflow-hidden backdrop-blur-md transition-all duration-300 ${s.border} ${s.glow} ${
              s.warn ? "border-amber-300 dark:border-amber-800/40 bg-amber-50/40 dark:bg-amber-950/20" : ""
            }`}
          >
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-semibold text-surface-500 dark:text-navy-400 tracking-wide uppercase">
                  {s.label}
                </p>
                <p className={`text-3xl font-extrabold font-data mt-2 ${
                  s.warn ? "text-amber-600 dark:text-amber-400" : "text-surface-900 dark:text-navy-100"
                }`}>
                  {s.value}
                </p>
                <p className="text-[11px] text-surface-400 dark:text-navy-400 mt-1">{s.sub}</p>
              </div>
              <div className="p-2.5 rounded-xl bg-surface-100 dark:bg-navy-800/80 border border-surface-200/50 dark:border-navy-700/50">
                {s.icon}
              </div>
            </div>
          </motion.div>
        ))}
      </motion.div>

      {/* Search & Filter Bar */}
      <div className="card-elevated p-3.5 flex flex-wrap items-center justify-between gap-3 relative z-10 backdrop-blur-md">
        <div className="relative flex-1 min-w-[220px] max-w-md">
          <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-surface-400 dark:text-navy-400 pointer-events-none" />
          <input
            type="search"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search vendor by name, registration #..."
            className="input pl-10 pr-9 py-2 text-sm w-full bg-surface-50 dark:bg-navy-800/80 border-surface-200 dark:border-navy-700 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 rounded-xl transition-all"
          />
          {search && (
            <button
              onClick={() => setSearch("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-600 dark:hover:text-navy-200 transition-colors"
            >
              <X size={14} />
            </button>
          )}
        </div>

        {/* Dropdown Filters */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Risk Tier */}
          <div className="flex items-center gap-1">
            <span className="text-[11px] font-semibold text-surface-500 dark:text-navy-400">Risk:</span>
            <select
              value={filterRisk}
              onChange={e => setFilterRisk(e.target.value)}
              className="px-2.5 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Risk Tiers</option>
              <option value="critical">Critical Risk</option>
              <option value="high">High Risk</option>
              <option value="medium">Medium Risk</option>
              <option value="low">Low Risk</option>
            </select>
          </div>

          {/* Win Rate */}
          <div className="flex items-center gap-1">
            <span className="text-[11px] font-semibold text-surface-500 dark:text-navy-400">Win Rate:</span>
            <select
              value={filterWinRate}
              onChange={e => setFilterWinRate(e.target.value)}
              className="px-2.5 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Win Rates</option>
              <option value="high">Monopoly Alert (&gt; 50%)</option>
              <option value="moderate">Normal Range (20–50%)</option>
              <option value="low">Low (&lt; 20%)</option>
            </select>
          </div>

          {/* Ownership Verification Filter */}
          <div className="flex items-center gap-1">
            <span className="text-[11px] font-semibold text-surface-500 dark:text-navy-400">Ownership:</span>
            <select
              value={filterOwnership}
              onChange={e => setFilterOwnership(e.target.value)}
              className="px-2.5 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Ownership</option>
              <option value="verified_connected">Verified · Connected</option>
              <option value="verified_independent">Verified · Independent</option>
              <option value="unverified">Insufficient Ownership Data</option>
            </select>
          </div>

          {/* Sort By */}
          <div className="flex items-center gap-1">
            <span className="text-[11px] font-semibold text-surface-500 dark:text-navy-400">Sort:</span>
            <select
              value={sortBy}
              onChange={e => setSortBy(e.target.value)}
              className="px-2.5 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold"
            >
              <option value="risk_rank">Risk Rank (#1 High)</option>
              <option value="ties">Flagged Cartel Ties</option>
              <option value="win_rate">Win Rate</option>
              <option value="bids">Total Proposals</option>
              <option value="name">Alphabetical</option>
            </select>
          </div>
        </div>

        {search && (
          <motion.span
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 font-data hidden sm:inline"
          >
            Matches {filtered.length} of {vendors.length}
          </motion.span>
        )}
      </div>

      {/* Content: Grid or Table */}
      <AnimatePresence mode="wait">
        {filtered.length === 0 ? (
          <EmptyState
            key="empty"
            preset="noData"
            title="No vendors found"
            description="Try changing your search keywords or upload a new vendor dataset."
            action={search ? (
              <button onClick={() => setSearch("")} className="btn-secondary text-xs">
                Clear Search Filter
              </button>
            ) : undefined}
          />
        ) : viewMode === "grid" ? (
          /* Sleek Card Grid View */
          <motion.div
            key="grid"
            variants={staggerContainer}
            initial="hidden"
            animate="visible"
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 relative z-10"
          >
            {filtered.map((v, i) => {
              const winPct = (v.win_rate * 100).toFixed(1);
              const highWin = v.win_rate > 0.5;
              return (
                <motion.div
                  key={v.id}
                  custom={i}
                  variants={fadeUp}
                  whileHover={{ y: -4, scale: 1.01, transition: { duration: 0.2 } }}
                  className={`card-elevated group relative flex flex-col justify-between overflow-hidden border transition-all duration-300 hover:shadow-lg ${
                    highWin
                      ? "border-amber-300/80 dark:border-amber-700/50 hover:border-amber-500"
                      : "hover:border-indigo-500/50"
                  }`}
                >
                  {/* Subtle top indicator strip */}
                  <div
                    className={`h-1 w-full absolute top-0 left-0 ${
                      highWin
                        ? "bg-gradient-to-r from-amber-400 to-red-500"
                        : "bg-gradient-to-r from-indigo-500 to-purple-500"
                    }`}
                  />

                  <div className="pt-2">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          {v.risk_rank && (
                            <span className="px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-500 font-mono text-[10px] font-bold">
                              Rank #{v.risk_rank}
                            </span>
                          )}
                          <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                            v.ownership_status === "verified_connected"
                              ? "bg-rose-500/15 text-rose-500"
                              : v.ownership_status === "verified_independent"
                                ? "bg-emerald-500/15 text-emerald-500"
                                : "bg-surface-200 dark:bg-navy-800 text-surface-500"
                          }`}>
                            {v.ownership_status === "verified_connected"
                              ? "Connected Ties"
                              : v.ownership_status === "verified_independent"
                                ? "Verified Ownership"
                                : "Unverified Ownership"}
                          </span>
                        </div>
                        <span className="text-[11px] font-mono text-surface-400 dark:text-navy-400 block mt-1">
                          #{v.id} &middot; {v.registration_number}
                        </span>
                        <h3 className="font-bold text-surface-900 dark:text-navy-100 text-base mt-1 line-clamp-1 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors">
                          {v.name}
                        </h3>
                      </div>
                      <div className={`px-2 py-0.5 rounded-full text-xs font-black font-data flex-shrink-0 ${
                        highWin
                          ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 animate-pulse"
                          : "bg-indigo-50 text-indigo-700 dark:bg-indigo-900/30 dark:text-indigo-300"
                      }`}>
                        {winPct}%
                      </div>
                    </div>

                    {/* Win rate progress bar */}
                    <div className="mt-4 space-y-1.5">
                      <div className="flex justify-between text-[11px] text-surface-500 dark:text-navy-400 font-data">
                        <span>Win Frequency</span>
                        <span>{v.wins} won / {v.total_bids} bids</span>
                      </div>
                      <div className="h-1.5 rounded-full bg-surface-100 dark:bg-navy-800 overflow-hidden">
                        <motion.div
                          className={`h-full rounded-full ${
                            highWin
                              ? "bg-gradient-to-r from-amber-500 to-rose-500"
                              : "bg-gradient-to-r from-indigo-500 to-purple-500"
                          }`}
                          initial={{ width: 0 }}
                          animate={{ width: `${Math.min(v.win_rate * 100, 100)}%` }}
                          transition={{ duration: 0.8, delay: i * 0.03, ease: "easeOut" }}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Card bottom action */}
                  <div className="mt-5 pt-3 border-t border-surface-100 dark:border-navy-700/60 flex items-center justify-between">
                    <span className="text-xs text-surface-400 dark:text-navy-400 flex items-center gap-1 font-medium">
                      <Award size={13} className="text-amber-500" />
                      {v.wins} Win{v.wins !== 1 ? "s" : ""}
                    </span>
                    <Link
                      to={`/vendors/${v.id}`}
                      className="inline-flex items-center gap-1 text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:text-indigo-500 group-hover:translate-x-0.5 transition-transform"
                    >
                      View Network Profile <ArrowRight size={13} />
                    </Link>
                  </div>
                </motion.div>
              );
            })}
          </motion.div>
        ) : (
          /* Elevated Table View */
          <motion.div
            key="table"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card-elevated p-0 overflow-hidden relative z-10 backdrop-blur-md"
          >
            <div className="overflow-x-auto">
              <table className="w-full min-w-[620px]">
                <thead>
                  <tr>
                    <th className="table-header pl-5 w-14">#</th>
                    <th className="table-header">Vendor Entity</th>
                    <th className="table-header">Registration Code</th>
                    <th className="table-header text-center">Total Bids</th>
                    <th className="table-header text-center">Tender Wins</th>
                    <th className="table-header pr-5 text-right">Win Frequency</th>
                    <th className="table-header pr-5 text-right">Action</th>
                  </tr>
                </thead>
                <motion.tbody variants={staggerContainer} initial="hidden" animate="visible">
                  {filtered.map((v, i) => {
                    const winPct = (v.win_rate * 100).toFixed(1);
                    const highWin = v.win_rate > 0.5;
                    return (
                      <motion.tr
                        key={v.id}
                        custom={i}
                        variants={rowVariants}
                        className="hover:bg-indigo-500/5 dark:hover:bg-navy-700/50 transition-colors group"
                      >
                        <td className="table-cell pl-5 font-data text-xs text-surface-400">{v.id}</td>
                        <td className="table-cell font-semibold text-sm">
                          <Link
                            to={`/vendors/${v.id}`}
                            className="text-surface-900 dark:text-navy-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors"
                          >
                            {v.name}
                          </Link>
                        </td>
                        <td className="table-cell font-data text-xs text-surface-500 dark:text-navy-400">
                          {v.registration_number}
                        </td>
                        <td className="table-cell font-data text-center text-xs font-bold text-surface-700 dark:text-navy-200">
                          {v.total_bids}
                        </td>
                        <td className="table-cell font-data text-center text-xs font-bold text-surface-700 dark:text-navy-200">
                          {v.wins}
                        </td>
                        <td className="table-cell pr-5 text-right">
                          <span className={`text-xs font-bold font-data px-2.5 py-0.5 rounded-full ${
                            highWin
                              ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 ring-1 ring-amber-400/40"
                              : "bg-surface-100 text-surface-700 dark:bg-navy-700 dark:text-navy-300"
                          }`}>
                            {winPct}%
                          </span>
                        </td>
                        <td className="table-cell pr-5 text-right">
                          <Link
                            to={`/vendors/${v.id}`}
                            className="inline-flex items-center gap-1 text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:underline"
                          >
                            Explore &rarr;
                          </Link>
                        </td>
                      </motion.tr>
                    );
                  })}
                </motion.tbody>
              </table>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
