/**
 * Vendor Profile — real data from /vendors/{id}, /vendors/{id}/bids,
 * /vendors/{id}/relationships.
 *
 * Relationship network: SVG force-directed-style layout with animated glowing
 * edge pulses, radiant node borders, and traveling energy particles.
 */
import { useEffect, useState, useMemo } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowLeft, Link2, Building2, Calendar, Mail, MapPin,
  Users2, Award, FileText, AlertTriangle, ShieldCheck,
  Cpu, HardHat, Activity, Briefcase, Package, GraduationCap,
  Shield, Layers, ChevronDown, ChevronUp, ArrowUpDown,
  LayoutGrid, ListFilter, CheckCircle2, SlidersHorizontal, Tag, Filter
} from "lucide-react";
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from "recharts";
import { fetchVendor, fetchVendorRelationships, fetchVendorBids, fetchVendors, fetchVendorTenderSimilarity } from "@/services/api";
import type { VendorSummary, VendorRelationship, VendorBidOut, RiskCategory, TenderSimilarity } from "@/types";
import RiskBadge from "@/components/RiskBadge";
import ErrorBanner from "@/components/ErrorBanner";
import EmptyState from "@/components/EmptyState";
import SkeletonLoader from "@/components/SkeletonLoader";
import { fadeUp, staggerContainer, rowVariants } from "@/lib/motion";

export const CATEGORY_META: Record<string, { label: string; color: string; bg: string; border: string; icon: any }> = {
  it_services:    { label: "IT & Digital Services",   color: "#6366F1", bg: "bg-indigo-500/10 text-indigo-500", border: "border-indigo-500/20", icon: Cpu },
  construction:   { label: "Construction & Works",    color: "#F59E0B", bg: "bg-amber-500/10 text-amber-500",   border: "border-amber-500/20", icon: Building2 },
  infrastructure: { label: "Infrastructure & Civil",  color: "#EC4899", bg: "bg-pink-500/10 text-pink-500",     border: "border-pink-500/20", icon: HardHat },
  healthcare:     { label: "Healthcare & Medical",    color: "#10B981", bg: "bg-emerald-500/10 text-emerald-500", border: "border-emerald-500/20", icon: Activity },
  consulting:     { label: "Consulting & Advisory",   color: "#8B5CF6", bg: "bg-violet-500/10 text-violet-500", border: "border-violet-500/20", icon: Briefcase },
  supplies:       { label: "Supplies & Procurement",  color: "#06B6D4", bg: "bg-cyan-500/10 text-cyan-500",     border: "border-cyan-500/20", icon: Package },
  education:      { label: "Education & Research",    color: "#3B82F6", bg: "bg-blue-500/10 text-blue-500",     border: "border-blue-500/20", icon: GraduationCap },
  defence:        { label: "Defence & Security",      color: "#EF4444", bg: "bg-rose-500/10 text-rose-500",     border: "border-rose-500/20", icon: Shield },
  other:          { label: "General & Miscellaneous", color: "#64748B", bg: "bg-slate-500/10 text-slate-400",   border: "border-slate-500/20", icon: Layers },
};

export function normalizeCategory(rawCat?: string, title?: string): string {
  if (rawCat && rawCat.trim()) {
    const c = rawCat.trim().toLowerCase();
    if (CATEGORY_META[c]) return c;
  }
  const t = (title || "").toLowerCase();
  if (t.includes("infrastruct") || t.includes("civil") || t.includes("road") || t.includes("maintenance")) return "infrastructure";
  if (t.includes("construct") || t.includes("building") || t.includes("renovate") || t.includes("works") || t.includes("action-items")) return "construction";
  if (t.includes("web") || t.includes("e-commerce") || t.includes("e-tail") || t.includes("software") || t.includes("cloud") || t.includes("platform") || t.includes("interface") || t.includes("bandwidth") || t.includes("wireless") || t.includes("data") || t.includes("application") || t.includes("schema") || t.includes("vortal")) return "it_services";
  if (t.includes("health") || t.includes("med") || t.includes("hospital") || t.includes("clinic") || t.includes("pharma")) return "healthcare";
  if (t.includes("supply") || t.includes("supplies") || t.includes("equipment") || t.includes("logistics") || t.includes("e-market") || t.includes("supply-chain") || t.includes("b2b")) return "supplies";
  if (t.includes("consult") || t.includes("methodolog") || t.includes("mindshare") || t.includes("initiative") || t.includes("strategy") || t.includes("relationship") || t.includes("model")) return "consulting";
  if (t.includes("defen") || t.includes("secur") || t.includes("surveillance")) return "defence";
  if (t.includes("edu") || t.includes("train") || t.includes("school") || t.includes("learn")) return "education";
  return "other";
}

const REL_META: Record<string, { label: string; color: string; weight: number }> = {
  shared_bank_account: { label: "Shared Bank Account", color: "#EF4444", weight: 4 },
  shared_director:     { label: "Shared Directors",    color: "#F97316", weight: 3 },
  shared_address:      { label: "Shared Address",      color: "#F59E0B", weight: 2 },
  co_bid_history:      { label: "Co-Bid History",      color: "#6366F1", weight: 1.5 },
};

// ── SVG relationship network ──────────────────────────────────────────────────

interface NetNode { id: number; label: string; isSelf: boolean; x: number; y: number; }
interface NetEdge { from: number; to: number; type: string; confidence: number; }

function RelationshipNetwork({
  selfId, selfName, relationships,
}: {
  selfId: number; selfName: string; relationships: VendorRelationship[];
}) {
  const [hoveredEdge, setHoveredEdge] = useState<number | null>(null);
  const SIZE  = 300;
  const CX    = SIZE / 2;
  const CY    = SIZE / 2;
  const R_OUTER = 105;

  const neighbours = useMemo(() => {
    const seen = new Map<number, string>();
    for (const r of relationships) {
      const otherId   = r.vendor_a_id === selfId ? r.vendor_b_id : r.vendor_a_id;
      const otherName = r.other_vendor_name ?? `Vendor #${otherId}`;
      seen.set(otherId, otherName);
    }
    return [...seen.entries()];
  }, [relationships, selfId]);

  const nodes: NetNode[] = [
    { id: selfId, label: selfName.length > 14 ? selfName.slice(0, 14) + "…" : selfName, isSelf: true, x: CX, y: CY },
    ...neighbours.map(([id, name], i) => {
      const angle = (2 * Math.PI * i) / neighbours.length - Math.PI / 2;
      return {
        id,
        label: name.length > 12 ? name.slice(0, 12) + "…" : name,
        isSelf: false,
        x: CX + R_OUTER * Math.cos(angle),
        y: CY + R_OUTER * Math.sin(angle),
      };
    }),
  ];

  const nodeMap = new Map(nodes.map(n => [n.id, n]));

  const edges: NetEdge[] = relationships.map(r => ({
    from:       r.vendor_a_id === selfId ? selfId : r.vendor_b_id,
    to:         r.vendor_a_id === selfId ? r.vendor_b_id : r.vendor_a_id,
    type:       r.relationship_type as string,
    confidence: r.confidence_score,
  }));

  if (neighbours.length === 0) return null;

  return (
    <div className="card-elevated relative overflow-hidden backdrop-blur-md">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded-lg bg-rose-500/10 text-rose-500">
            <Link2 size={15} />
          </div>
          <h3 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wider">
            Collusion Network Map
          </h3>
        </div>
        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-500 border border-rose-500/20">
          {relationships.length} links found
        </span>
      </div>

      <svg width={SIZE} height={SIZE} viewBox={`0 0 ${SIZE} ${SIZE}`} className="mx-auto block overflow-visible">
        <defs>
          <radialGradient id="centerGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#6366F1" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#6366F1" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Ambient Center Glow */}
        <circle cx={CX} cy={CY} r={48} fill="url(#centerGlow)" />

        {/* Edges */}
        {edges.map((e, i) => {
          const from = nodeMap.get(e.from);
          const to   = nodeMap.get(e.to);
          if (!from || !to) return null;
          const meta  = REL_META[e.type] ?? { color: "#94A3B8", weight: 1.5 };
          const isHovered = hoveredEdge === i;
          const rel = relationships[i];
          
          // Calculate midpoint for tooltip
          const midX = (from.x + to.x) / 2;
          const midY = (from.y + to.y) / 2;
          
          return (
            <g key={i}>
              <motion.line
                x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                stroke={meta.color}
                strokeWidth={meta.weight * (0.8 + e.confidence * 1.5) * (isHovered ? 1.5 : 1)}
                strokeOpacity={isHovered ? 0.9 : 0.6}
                strokeDasharray="4 2"
                initial={{ pathLength: 0, opacity: 0 }}
                animate={{ pathLength: 1, opacity: isHovered ? 0.9 : 0.6 }}
                transition={{ delay: 0.15 + i * 0.08, duration: 0.6 }}
                onMouseEnter={() => setHoveredEdge(i)}
                onMouseLeave={() => setHoveredEdge(null)}
                style={{ cursor: 'pointer' }}
              />
              {/* Animated energy orb travelling the edge */}
              <motion.circle
                r={3.5}
                fill={meta.color}
                animate={{
                  cx: [from.x, to.x, from.x],
                  cy: [from.y, to.y, from.y],
                  opacity: [0.95, 0.95, 0.1],
                }}
                transition={{ duration: 2.5, repeat: Infinity, delay: i * 0.35, ease: "easeInOut" }}
              />
              {/* Hover tooltip with evidence details */}
              {isHovered && (
                <g>
                  <motion.rect
                    x={midX - 70}
                    y={midY - 35}
                    width={140}
                    height={rel.first_observed && rel.last_observed ? 60 : 45}
                    rx={8}
                    fill="#1E1B4B"
                    stroke={meta.color}
                    strokeWidth={1.5}
                    initial={{ opacity: 0, scale: 0.8 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.2 }}
                  />
                  <motion.text
                    x={midX}
                    y={midY - 20}
                    textAnchor="middle"
                    fontSize={8}
                    fill={meta.color}
                    fontFamily="Manrope"
                    fontWeight="700"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                  >
                    {meta.label}
                  </motion.text>
                  <motion.text
                    x={midX}
                    y={midY - 8}
                    textAnchor="middle"
                    fontSize={7}
                    fill="#94A3B8"
                    fontFamily="JetBrains Mono"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                  >
                    Confidence: {(e.confidence * 100).toFixed(0)}%
                  </motion.text>
                  {rel.first_observed && (
                    <motion.text
                      x={midX}
                      y={midY + 4}
                      textAnchor="middle"
                      fontSize={6}
                      fill="#64748B"
                      fontFamily="JetBrains Mono"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                    >
                      First: {new Date(rel.first_observed).toLocaleDateString('en-US', { year: '2-digit', month: 'short' })}
                    </motion.text>
                  )}
                  {rel.last_observed && (
                    <motion.text
                      x={midX}
                      y={midY + 14}
                      textAnchor="middle"
                      fontSize={6}
                      fill="#64748B"
                      fontFamily="JetBrains Mono"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                    >
                      Last: {new Date(rel.last_observed).toLocaleDateString('en-US', { year: '2-digit', month: 'short' })}
                    </motion.text>
                  )}
                </g>
              )}
            </g>
          );
        })}

        {/* Nodes */}
        {nodes.map((n, i) => (
          <g key={n.id}>
            {/* Outer pulsating ring for active vendor */}
            {n.isSelf && (
              <motion.circle
                cx={n.x} cy={n.y} r={28}
                fill="none"
                stroke="#818CF8"
                strokeWidth={1}
                animate={{ scale: [1, 1.25, 1], opacity: [0.6, 0, 0.6] }}
                transition={{ repeat: Infinity, duration: 2.2, ease: "easeInOut" }}
              />
            )}

            <motion.circle
              cx={n.x} cy={n.y} r={n.isSelf ? 22 : 16}
              fill={n.isSelf ? "#4F46E5" : "#1E1B4B"}
              stroke={n.isSelf ? "#A5B4FC" : "#6366F1"}
              strokeWidth={n.isSelf ? 2.5 : 1.5}
              initial={{ scale: 0, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ delay: 0.1 + i * 0.06, type: "spring", stiffness: 320, damping: 20 }}
            />
            <motion.text
              x={n.x} y={n.y + (n.isSelf ? 35 : 28)}
              textAnchor="middle"
              fontSize={n.isSelf ? 9 : 8}
              fill="#94A3B8"
              fontWeight={n.isSelf ? "700" : "500"}
              fontFamily="Manrope, sans-serif"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.25 + i * 0.06 }}
            >
              {n.label}
            </motion.text>
            {!n.isSelf && (
              <motion.text
                x={n.x} y={n.y + 3} textAnchor="middle"
                fontSize={7} fill="#C7D2FE" fontFamily="JetBrains Mono"
                initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                transition={{ delay: 0.3 + i * 0.06 }}
              >
                #{n.id}
              </motion.text>
            )}
            {n.isSelf && (
              <motion.text
                x={n.x} y={n.y + 4} textAnchor="middle"
                fontSize={8} fill="white" fontFamily="Manrope"
                fontWeight="800"
                initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                transition={{ delay: 0.2 }}
              >
                TARGET
              </motion.text>
            )}
          </g>
        ))}
      </svg>

      {/* Legend */}
      <div className="flex flex-wrap gap-2.5 mt-3 justify-center pt-2 border-t border-surface-100 dark:border-navy-700/60">
        {[...new Set(edges.map(e => e.type))].map(type => {
          const meta = REL_META[type] ?? { label: type, color: "#94A3B8" };
          return (
            <div key={type} className="flex items-center gap-1.5 text-[10px] text-surface-500 dark:text-navy-400 font-medium">
              <span className="w-2.5 h-2.5 rounded-full shadow-sm" style={{ background: meta.color }} />
              {meta.label}
            </div>
          );
        })}
      </div>

      {/* Detailed Evidence List */}
      <div className="mt-4 pt-4 border-t border-surface-100 dark:border-navy-700/60">
        <h4 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wider mb-3 flex items-center gap-1.5">
          <Shield size={12} className="text-rose-500" />
          Relationship Evidence Details
        </h4>
        <div className="space-y-2 max-h-64 overflow-y-auto scrollbar-thin scrollbar-thumb-navy-700">
          {relationships.map((rel, idx) => {
            const meta = REL_META[rel.relationship_type] ?? { label: rel.relationship_type, color: "#94A3B8" };
            return (
              <div 
                key={idx} 
                className="p-2.5 rounded-lg bg-surface-50 dark:bg-navy-800/40 border border-surface-200 dark:border-navy-700 hover:border-rose-300 dark:hover:border-rose-700/50 transition-colors"
              >
                <div className="flex items-start justify-between gap-2 mb-1">
                  <div className="flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full" style={{ background: meta.color }} />
                    <span className="text-xs font-semibold text-surface-800 dark:text-navy-100">
                      {rel.other_vendor_name ?? `Vendor #${rel.vendor_a_id === selfId ? rel.vendor_b_id : rel.vendor_a_id}`}
                    </span>
                  </div>
                  <span className="text-[10px] font-mono font-bold text-rose-500">
                    {(rel.confidence_score * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="text-[11px] text-surface-600 dark:text-navy-300">
                  <strong style={{ color: meta.color }}>{meta.label}</strong>
                  {rel.first_observed && rel.last_observed && (
                    <span className="text-surface-500 dark:text-navy-400 ml-1">
                      · First detected: {new Date(rel.first_observed).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })}
                      {rel.first_observed !== rel.last_observed && ` · Last: ${new Date(rel.last_observed).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })}`}
                    </span>
                  )}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function VendorProfile() {
  const navigate   = useNavigate();
  const { id }     = useParams<{ id: string }>();
  const vendorId   = parseInt(id ?? "0");

  const [allVendors, setAllVendors] = useState<VendorSummary[]>([]);
  const [selectedRiskTier, setSelectedRiskTier] = useState<string>("ALL");

  const [vendor,  setVendor]  = useState<VendorSummary | null>(null);
  const [rels,    setRels]    = useState<VendorRelationship[]>([]);
  const [bids,    setBids]    = useState<VendorBidOut[]>([]);
  const [similarTenders, setSimilarTenders] = useState<TenderSimilarity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState<string | null>(null);

  // Load all vendors for dropdown
  useEffect(() => {
    fetchVendors(0, 100).then(setAllVendors).catch(() => {});
  }, []);

  const dropdownVendors = useMemo(() => {
    if (selectedRiskTier === "ALL") return allVendors;
    return allVendors.filter(v => (v.risk_category || "low") === selectedRiskTier);
  }, [allVendors, selectedRiskTier]);

  const load = () => {
    setLoading(true); setError(null);
    Promise.all([
      fetchVendor(vendorId),
      fetchVendorRelationships(vendorId),
      fetchVendorBids(vendorId),
      fetchVendorTenderSimilarity(vendorId, 0.6, 20).catch(() => []), // Don't fail if similarity endpoint errors
    ])
      .then(([v, r, b, s]) => { setVendor(v); setRels(r); setBids(b); setSimilarTenders(s); })
      .catch(e => setError(e instanceof Error ? e.message : "Failed to load vendor profile."))
      .finally(() => setLoading(false));
  };

  useEffect(load, [vendorId]);

  // ── Category and Sorting States ───────────────────────────────────────────
  const [viewMode, setViewMode] = useState<"grouped" | "table">("grouped");
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [sortBy, setSortBy] = useState<"category" | "risk" | "value" | "date" | "outcome">("risk");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [collapsedCats, setCollapsedCats] = useState<Record<string, boolean>>({});

  const toggleCatCollapse = (catKey: string) => {
    setCollapsedCats(prev => ({ ...prev, [catKey]: !prev[catKey] }));
  };

  const collapseAll = () => {
    const next: Record<string, boolean> = {};
    Object.keys(CATEGORY_META).forEach(k => { next[k] = true; });
    setCollapsedCats(next);
  };

  const expandAll = () => {
    setCollapsedCats({});
  };

  // Group bids by category
  const categorizedData = useMemo(() => {
    const groups: Record<string, {
      key: string;
      label: string;
      meta: typeof CATEGORY_META[string];
      bids: (VendorBidOut & { categoryKey: string })[];
      totalAmount: number;
      wins: number;
      winRate: number;
      highestRisk: RiskCategory | null;
    }> = {};

    bids.forEach(b => {
      const catKey = normalizeCategory(b.tender_category, b.tender_title);
      if (!groups[catKey]) {
        const meta = CATEGORY_META[catKey] || CATEGORY_META.other;
        groups[catKey] = {
          key: catKey,
          label: meta.label,
          meta,
          bids: [],
          totalAmount: 0,
          wins: 0,
          winRate: 0,
          highestRisk: null,
        };
      }
      groups[catKey].bids.push({ ...b, categoryKey: catKey });
      groups[catKey].totalAmount += b.bid_amount || 0;
      if (b.is_winner) groups[catKey].wins += 1;
    });

    Object.values(groups).forEach(g => {
      g.winRate = g.bids.length > 0 ? (g.wins / g.bids.length) * 100 : 0;
      const risks = g.bids.map(b => (b.risk_category?.toLowerCase() || "") as RiskCategory).filter(Boolean);
      if (risks.includes("critical")) g.highestRisk = "critical";
      else if (risks.includes("high")) g.highestRisk = "high";
      else if (risks.includes("medium")) g.highestRisk = "medium";
      else if (risks.includes("low")) g.highestRisk = "low";
    });

    return groups;
  }, [bids]);

  // Risk weight helper for sorting
  const riskWeight = (r?: string) => {
    const s = (r || "").toLowerCase();
    if (s === "critical") return 4;
    if (s === "high") return 3;
    if (s === "medium") return 2;
    if (s === "low") return 1;
    return 0;
  };

  // Sort bids function
  const sortBidsList = (list: (VendorBidOut & { categoryKey: string })[]) => {
    return [...list].sort((a, b) => {
      let diff = 0;
      if (sortBy === "category") {
        diff = a.categoryKey.localeCompare(b.categoryKey);
      } else if (sortBy === "risk") {
        diff = (riskWeight(a.risk_category) - riskWeight(b.risk_category));
      } else if (sortBy === "value") {
        diff = (a.bid_amount - b.bid_amount);
      } else if (sortBy === "outcome") {
        diff = (Number(a.is_winner) - Number(b.is_winner));
      } else if (sortBy === "date") {
        const da = a.submission_date ? new Date(a.submission_date).getTime() : 0;
        const db = b.submission_date ? new Date(b.submission_date).getTime() : 0;
        diff = da - db;
      }
      return sortOrder === "desc" ? -diff : diff;
    });
  };

  // Flat filtered & sorted bids
  const filteredBids = useMemo(() => {
    let list = bids.map(b => ({ ...b, categoryKey: normalizeCategory(b.tender_category, b.tender_title) }));
    if (selectedCategory) {
      list = list.filter(b => b.categoryKey === selectedCategory);
    }
    return sortBidsList(list);
  }, [bids, selectedCategory, sortBy, sortOrder]);

  const activeCategoryKeys = useMemo(() => {
    return Object.keys(categorizedData).sort((a, b) => {
      return categorizedData[b].bids.length - categorizedData[a].bids.length;
    });
  }, [categorizedData]);

  const temporalBidsData = useMemo(() => {
    const byMonth: Record<string, { month: string; bids: number; wins: number; avgAmountM: number; totalAmt: number }> = {};
    for (const b of bids) {
      const m = b.submission_date ? b.submission_date.slice(0, 7) : "Undated";
      if (!byMonth[m]) byMonth[m] = { month: m, bids: 0, wins: 0, avgAmountM: 0, totalAmt: 0 };
      byMonth[m].bids += 1;
      if (b.is_winner) byMonth[m].wins += 1;
      byMonth[m].totalAmt += Number(b.bid_amount || 0);
    }
    return Object.values(byMonth)
      .filter((x) => x.month !== "Undated")
      .sort((a, b) => a.month.localeCompare(b.month))
      .slice(-12)
      .map((x) => ({
        month: x.month,
        Bids: x.bids,
        Wins: x.wins,
        AvgBidK: x.bids ? Math.round(x.totalAmt / x.bids / 1000) : 0,
      }));
  }, [bids]);

  if (loading) return <SkeletonLoader preset="detail" />;
  if (!vendor) return <ErrorBanner message={error ?? "Vendor entity not found."} />;

  const winPct = vendor.total_bids > 0
    ? (vendor.wins / vendor.total_bids * 100).toFixed(1)
    : "0.0";
  const highWin = parseFloat(winPct) > 50;

  let directors: string[] = [];
  try {
    directors = Array.isArray(vendor.directors)
      ? vendor.directors
      : JSON.parse(vendor.directors as any);
  } catch {
    directors = [];
  }

  return (
    <div className="space-y-6 relative">
      <div className="absolute -top-10 -left-10 w-96 h-96 bg-indigo-500/10 dark:bg-indigo-500/15 rounded-full blur-3xl pointer-events-none animate-blob" />
      <div className="absolute top-40 -right-10 w-80 h-80 bg-purple-500/10 dark:bg-violet-500/15 rounded-full blur-3xl pointer-events-none animate-blob animation-delay-2000" />

      {/* Back button */}
      <Link
        to="/vendors"
        className="inline-flex items-center gap-1.5 text-sm text-surface-500 dark:text-navy-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors font-medium relative z-10"
      >
        <ArrowLeft size={15} /> Back to Vendor Directory
      </Link>

      {/* Quick Vendor Dossier Selector Bar */}
      <div className="bg-surface-100/70 dark:bg-navy-900/60 backdrop-blur-md p-4 rounded-2xl border border-surface-200 dark:border-navy-800 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4 relative z-10">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-indigo-500/10 text-indigo-500 flex items-center justify-center">
            <Building2 size={16} />
          </div>
          <div>
            <span className="text-xs font-bold text-surface-900 dark:text-white block">
              Vendor Dossier Navigator (Quick Switch):
            </span>
            <span className="text-[11px] text-surface-500 dark:text-navy-400 block">
              1st Filter Risk Tier → 2nd Select Vendor to inspect collusion &amp; bidding profile
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Risk Tier Dropdown */}
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">Risk Tier:</span>
            <select
              value={selectedRiskTier}
              onChange={e => setSelectedRiskTier(e.target.value)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
            >
              <option value="ALL">All Risk Tiers ({allVendors.length} Vendors)</option>
              <option value="critical">Critical Risk</option>
              <option value="high">High Risk</option>
              <option value="medium">Medium Risk</option>
              <option value="low">Low Risk</option>
            </select>
          </div>

          {/* Vendor Selector Dropdown */}
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-surface-600 dark:text-navy-300">Vendor:</span>
            <select
              value={vendorId}
              onChange={e => navigate(`/vendors/${e.target.value}`)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold max-w-xs"
            >
              {dropdownVendors.map(v => (
                <option key={v.id} value={v.id}>
                  #{v.id} - {v.name} ({v.wins}/{v.total_bids} wins)
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Header Profile Banner */}
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        className="card-elevated p-6 relative z-10 backdrop-blur-md flex flex-col sm:flex-row sm:items-center justify-between gap-5"
      >
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-indigo-600 via-purple-600 to-pink-600 flex items-center justify-center text-white text-3xl flex-shrink-0 shadow-glow-indigo">
            <Building2 size={30} />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="page-title leading-snug">{vendor.name}</h1>
              {highWin && (
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 ring-1 ring-amber-400/40 animate-pulse">
                  High Win Rate Alert
                </span>
              )}
            </div>
            <p className="page-subtitle font-data mt-0.5">
              Registration Code: <span className="font-semibold">{vendor.registration_number}</span> &middot; Vendor ID #{vendor.id}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to="/tenders"
            className="btn-secondary text-xs px-3.5 py-2 flex items-center gap-1.5"
          >
            <FileText size={13} /> View Tenders
          </Link>
        </div>
      </motion.div>

      {/* KPI Stats Row */}
      <motion.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-2 sm:grid-cols-4 gap-4 relative z-10"
      >
        {[
          { label: "Submitted Bids", value: vendor.total_bids, icon: <FileText size={16} className="text-indigo-500" /> },
          { label: "Contract Wins", value: vendor.wins, icon: <Award size={16} className="text-emerald-500" /> },
          {
            label: "Win Frequency",
            value: `${winPct}%`,
            warn: highWin,
            icon: <ShieldCheck size={16} className={highWin ? "text-amber-500" : "text-blue-500"} />,
          },
          {
            label: "Flagged Collusion Ties",
            value: rels.length,
            warn: rels.length > 0,
            icon: <AlertTriangle size={16} className="text-rose-500" />,
          },
        ].map((s, i) => (
          <motion.div
            key={s.label}
            custom={i}
            variants={fadeUp}
            whileHover={{ y: -3, transition: { duration: 0.2 } }}
            className={`card-elevated p-4 backdrop-blur-md ${
              s.warn ? "border-amber-300 dark:border-amber-800/40 bg-amber-50/30 dark:bg-amber-950/20" : ""
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-surface-500 dark:text-navy-400 font-semibold">{s.label}</span>
              <div className="p-1.5 rounded-lg bg-surface-100 dark:bg-navy-800">
                {s.icon}
              </div>
            </div>
            <p className={`text-2xl font-black font-data ${
              s.warn ? "text-amber-600 dark:text-amber-400" : "text-surface-900 dark:text-navy-100"
            }`}>
              {s.value}
            </p>
          </motion.div>
        ))}
      </motion.div>

      {/* HHI Market Concentration Analysis */}
      {vendor.department_concentration && (
        <div className="card-elevated p-5 space-y-4 relative z-10">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <div className="p-1.5 rounded-lg bg-violet-500/10 text-violet-500">
                <Activity size={15} />
              </div>
              <div>
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  HHI Market Concentration Analysis
                </h3>
                <p className="text-xs text-surface-500 dark:text-navy-400">
                  Herfindahl-Hirschman Index: Measures vendor's department dominance
                </p>
              </div>
            </div>
            {vendor.total_awarded_value !== undefined && (
              <div className="text-right">
                <p className="text-[10px] uppercase text-surface-400 dark:text-navy-500 font-semibold tracking-wider">Total Flagged Contract Value</p>
                <p className="text-lg font-black font-mono text-rose-500 dark:text-rose-400">
                  ${Number(vendor.total_awarded_value).toLocaleString()}
                </p>
                <p className="text-[10px] text-surface-500 dark:text-navy-400 mt-0.5">
                  Across {vendor.wins} won contract{vendor.wins !== 1 ? 's' : ''}
                </p>
              </div>
            )}
          </div>

          {/* HHI Score Badge & Interpretation */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-gradient-to-br from-violet-50 to-purple-50 dark:from-violet-950/30 dark:to-purple-950/30 border border-violet-200 dark:border-violet-800/40">
              <p className="text-[10px] uppercase font-bold text-violet-600 dark:text-violet-400 mb-1">HHI Score</p>
              <p className="text-3xl font-black font-mono text-violet-700 dark:text-violet-300">
                {vendor.department_concentration.hhi.toFixed(0)}
              </p>
              <p className="text-[11px] text-violet-600 dark:text-violet-400 mt-1">
                {vendor.department_concentration.hhi < 1500 ? "Competitive" : vendor.department_concentration.hhi < 2500 ? "Moderate Concentration" : "High Concentration"}
              </p>
            </div>

            <div className="p-4 rounded-xl bg-gradient-to-br from-indigo-50 to-blue-50 dark:from-indigo-950/30 dark:to-blue-950/30 border border-indigo-200 dark:border-indigo-800/40">
              <p className="text-[10px] uppercase font-bold text-indigo-600 dark:text-indigo-400 mb-1">Top Department</p>
              <p className="text-sm font-bold text-indigo-900 dark:text-indigo-100 leading-tight mb-1">
                {vendor.department_concentration.top_department || "N/A"}
              </p>
              <p className="text-xs text-indigo-600 dark:text-indigo-400">
                <span className="text-xl font-black">{vendor.department_concentration.top_department_share_pct}%</span> market share
              </p>
            </div>

            <div className="p-4 rounded-xl bg-gradient-to-br from-emerald-50 to-teal-50 dark:from-emerald-950/30 dark:to-teal-950/30 border border-emerald-200 dark:border-emerald-800/40">
              <p className="text-[10px] uppercase font-bold text-emerald-600 dark:text-emerald-400 mb-1">Win Rate</p>
              <p className="text-3xl font-black font-mono text-emerald-700 dark:text-emerald-300">
                {winPct}%
              </p>
              <p className="text-[11px] text-emerald-600 dark:text-emerald-400 mt-1">
                {vendor.wins} wins / {vendor.total_bids} bids
              </p>
            </div>
          </div>

          {/* Department Breakdown */}
          {vendor.department_concentration.departments.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wider">
                  Department-Wise Bidding Activity
                </h4>
                <span className="text-[10px] text-surface-500 dark:text-navy-400 font-mono">
                  {vendor.department_concentration.departments.length} department{vendor.department_concentration.departments.length !== 1 ? 's' : ''}
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
                {vendor.department_concentration.departments.map((d) => {
                  const winRate = d.bids > 0 ? ((d.wins / d.bids) * 100).toFixed(1) : "0.0";
                  return (
                    <div key={d.department} className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 space-y-2 hover:border-indigo-300 dark:hover:border-indigo-700 transition-colors">
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold text-surface-800 dark:text-navy-100 leading-tight">{d.department}</span>
                        <span className="font-mono text-indigo-500 font-bold whitespace-nowrap">{d.share_pct}%</span>
                      </div>
                      <div className="w-full h-2 rounded-full bg-surface-200 dark:bg-navy-700 overflow-hidden">
                        <div 
                          className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full transition-all" 
                          style={{ width: `${Math.min(100, d.share_pct)}%` }} 
                        />
                      </div>
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-surface-500 dark:text-navy-400">
                          {d.bids} bid{d.bids !== 1 ? 's' : ''} · {d.wins} win{d.wins !== 1 ? 's' : ''}
                        </span>
                        <span className={`font-mono font-bold ${parseFloat(winRate) > 50 ? 'text-amber-500' : 'text-emerald-500'}`}>
                          {winRate}%
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* HHI Interpretation Guide */}
          <div className="p-3 rounded-xl bg-indigo-50/50 dark:bg-indigo-950/20 border border-indigo-200 dark:border-indigo-800/40">
            <p className="text-[11px] text-indigo-700 dark:text-indigo-300 leading-relaxed">
              <strong>HHI Interpretation:</strong> The Herfindahl-Hirschman Index ranges from 0–10,000. 
              Scores below 1,500 indicate competitive bidding across departments. 
              Scores between 1,500–2,500 suggest moderate concentration (potential market allocation). 
              Scores above 2,500 signal high concentration warranting investigation for bid-rigging patterns.
            </p>
          </div>
        </div>
      )}

      {/* Temporal Bidding Patterns */}
      {temporalBidsData.length > 0 && (
        <div className="card-elevated p-5 space-y-3 relative z-10">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-surface-800 dark:text-navy-100">
                Temporal Bidding &amp; Win Frequency Patterns
              </h2>
              <p className="text-xs text-surface-400 dark:text-navy-500">
                Monthly bid participation vs. contract awards across observed submission dates
              </p>
            </div>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={temporalBidsData} margin={{ top: 6, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="Bids" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Wins" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Details + Network 2-column grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 relative z-10">
        {/* Left (2 cols): Details & Bid History */}
        <div className="lg:col-span-2 space-y-6">
          {/* Corporate info */}
          <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated backdrop-blur-md">
            <h2 className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-widest mb-4">
              Registered Corporate Attributes
            </h2>
            <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-4">
              {[
                { label: "Registered Address", value: vendor.address ?? "Not recorded", icon: <MapPin size={14} className="text-indigo-500" /> },
                { label: "Incorporation Date", value: vendor.incorporation_date ?? "Not recorded", icon: <Calendar size={14} className="text-purple-500" /> },
                { label: "Official Contact", value: vendor.contact_email ?? "Not recorded", icon: <Mail size={14} className="text-emerald-500" /> },
                {
                  label: "Board of Directors",
                  value: directors.length > 0 ? directors.join(", ") : "No directors catalogued",
                  icon: <Users2 size={14} className="text-amber-500" />,
                },
              ].map(item => (
                <div key={item.label} className="p-3 rounded-xl bg-surface-50/80 dark:bg-navy-800/50 border border-surface-100 dark:border-navy-700/60">
                  <dt className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase flex items-center gap-1.5 mb-1">
                    {item.icon} {item.label}
                  </dt>
                  <dd className="text-sm text-surface-800 dark:text-navy-100 font-medium">
                    {item.value}
                  </dd>
                </div>
              ))}
            </dl>
          </motion.div>

          {/* Category-Wise Procurement Bids Showcase */}
          <motion.div id="category-audit-section" variants={fadeUp} initial="hidden" animate="visible" className="card-elevated p-0 overflow-hidden backdrop-blur-md">
            {/* Top Toolbar */}
            <div className="px-5 py-4 border-b border-surface-100 dark:border-navy-700/70 flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-sm font-bold text-surface-800 dark:text-navy-100">
                    Historical Procurement Bids
                  </h2>
                  <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
                    Category Audit View
                  </span>
                </div>
                <p className="text-xs text-surface-400 dark:text-navy-400 mt-0.5">
                  {bids.length} tenders recorded across {activeCategoryKeys.length} specialized market sectors
                </p>
              </div>

              {/* View mode toggle + Quick Expand/Collapse */}
              <div className="flex items-center gap-2 flex-wrap">
                <div className="inline-flex rounded-xl p-1 bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700">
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
                  <button
                    onClick={() => setViewMode("table")}
                    className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-bold transition-all ${
                      viewMode === "table"
                        ? "bg-white dark:bg-navy-900 text-indigo-600 dark:text-indigo-400 shadow-sm"
                        : "text-surface-500 dark:text-navy-400 hover:text-surface-800 dark:hover:text-navy-200"
                    }`}
                  >
                    <ListFilter size={13} /> Flat Audit Table
                  </button>
                </div>

                {viewMode === "grouped" && (
                  <div className="flex items-center gap-1">
                    <button
                      onClick={expandAll}
                      className="px-2 py-1 text-[11px] font-semibold text-surface-500 dark:text-navy-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
                    >
                      Expand All
                    </button>
                    <span className="text-surface-300 dark:text-navy-700">&middot;</span>
                    <button
                      onClick={collapseAll}
                      className="px-2 py-1 text-[11px] font-semibold text-surface-500 dark:text-navy-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
                    >
                      Collapse All
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* Category Filter Pills & Sorter Controls */}
            <div className="px-5 py-3 bg-surface-50/60 dark:bg-navy-900/40 border-b border-surface-100 dark:border-navy-700/60 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              {/* Category Pills */}
              <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0 scrollbar-thin">
                <button
                  onClick={() => setSelectedCategory("")}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 whitespace-nowrap transition-all ${
                    selectedCategory === ""
                      ? "bg-indigo-600 text-white shadow-glow-indigo"
                      : "bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                  }`}
                >
                  <Tag size={12} />
                  <span>All Categories</span>
                  <span className={`text-[10px] px-1.5 py-0.2 rounded-full font-data ${
                    selectedCategory === "" ? "bg-white/20 text-white" : "bg-surface-200 dark:bg-navy-700 text-surface-600 dark:text-navy-300"
                  }`}>
                    {bids.length}
                  </span>
                </button>

                {activeCategoryKeys.map(catKey => {
                  const grp = categorizedData[catKey];
                  const Icon = grp.meta.icon;
                  const isSelected = selectedCategory === catKey;
                  return (
                    <button
                      key={catKey}
                      onClick={() => setSelectedCategory(isSelected ? "" : catKey)}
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
                        {grp.bids.length}
                      </span>
                    </button>
                  );
                })}
              </div>

              {/* Sorter Selector */}
              <div className="flex items-center gap-2 flex-shrink-0">
                <span className="text-xs font-semibold text-surface-400 dark:text-navy-400 flex items-center gap-1">
                  <SlidersHorizontal size={12} /> Sort:
                </span>
                <select
                  value={sortBy}
                  onChange={e => setSortBy(e.target.value as any)}
                  className="input py-1 px-2.5 text-xs rounded-xl font-medium"
                >
                  <option value="category">Category (A &rarr; Z)</option>
                  <option value="risk">Assessed Risk (Critical first)</option>
                  <option value="value">Bid Value (Highest first)</option>
                  <option value="outcome">Outcome (Wins first)</option>
                  <option value="date">Submission Date</option>
                </select>
                <button
                  onClick={() => setSortOrder(prev => prev === "asc" ? "desc" : "asc")}
                  title={`Order: ${sortOrder === "asc" ? "Ascending" : "Descending"}`}
                  className="p-1.5 rounded-xl bg-surface-100 dark:bg-navy-800 hover:bg-surface-200 dark:hover:bg-navy-700 text-surface-600 dark:text-navy-300 transition-colors"
                >
                  <ArrowUpDown size={13} className={sortOrder === "asc" ? "rotate-180 transition-transform" : "transition-transform"} />
                </button>
              </div>
            </div>

            {/* Bids Container */}
            {bids.length === 0 ? (
              <EmptyState
                preset="noData"
                title="No bids on record"
                description="This contractor has not participated in any audited tenders yet."
              />
            ) : viewMode === "grouped" ? (
              /* ── Grouped by Category View ── */
              <div className="divide-y divide-surface-100 dark:divide-navy-700/60 p-4 space-y-4">
                {(selectedCategory ? [selectedCategory] : activeCategoryKeys).map((catKey) => {
                  const grp = categorizedData[catKey];
                  if (!grp || grp.bids.length === 0) return null;
                  const Icon = grp.meta.icon;
                  const isCollapsed = !!collapsedCats[catKey];
                  const sortedCatBids = sortBidsList(grp.bids);

                  return (
                    <motion.div
                      key={catKey}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="rounded-2xl border border-surface-200/80 dark:border-navy-700/80 overflow-hidden bg-white/70 dark:bg-navy-800/40 backdrop-blur-md shadow-sm"
                    >
                      {/* Accordion Header */}
                      <button
                        onClick={() => toggleCatCollapse(catKey)}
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
                                {grp.bids.length} {grp.bids.length === 1 ? "tender" : "tenders"}
                              </span>
                            </div>
                            <p className="text-xs text-surface-400 dark:text-navy-400 mt-0.5 font-data">
                              Total Bid Volume: <span className="font-semibold text-surface-700 dark:text-navy-200">{grp.totalAmount.toLocaleString()}</span>
                            </p>
                          </div>
                        </div>

                        {/* Right stats + Chevron */}
                        <div className="flex items-center gap-4 flex-shrink-0">
                          <div className="hidden sm:flex items-center gap-3 text-right">
                            <div>
                              <p className="text-xs font-bold text-surface-800 dark:text-navy-200 font-data">
                                {grp.wins} / {grp.bids.length} wins
                              </p>
                              <p className="text-[10px] text-surface-400">
                                {grp.winRate.toFixed(1)}% win rate
                              </p>
                            </div>
                            {grp.highestRisk && (
                              <div className="pl-2 border-l border-surface-200 dark:border-navy-700">
                                <RiskBadge level={grp.highestRisk} size="sm" />
                              </div>
                            )}
                          </div>

                          <div className="p-1.5 rounded-lg bg-surface-100 dark:bg-navy-700 text-surface-500 dark:text-navy-300">
                            {isCollapsed ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
                          </div>
                        </div>
                      </button>

                      {/* Accordion Table Content */}
                      <AnimatePresence>
                        {!isCollapsed && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: "auto", opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            transition={{ duration: 0.2 }}
                            className="border-t border-surface-100 dark:border-navy-700/60 overflow-x-auto"
                          >
                            <table className="w-full min-w-[550px]">
                              <thead>
                                <tr className="bg-surface-50/50 dark:bg-navy-900/30">
                                  <th className="table-header pl-5">Tender Reference</th>
                                  <th className="table-header">Department</th>
                                  <th className="table-header">Bid Value</th>
                                  <th className="table-header">Submitted</th>
                                  <th className="table-header">Outcome</th>
                                  <th className="table-header pr-5 text-right">Assessed Risk</th>
                                </tr>
                              </thead>
                              <tbody>
                                {sortedCatBids.map((b) => (
                                  <tr
                                    key={b.bid_id}
                                    className="hover:bg-indigo-500/5 dark:hover:bg-navy-700/40 transition-colors border-b border-surface-50 dark:border-navy-800/40 last:border-0"
                                  >
                                    <td className="table-cell pl-5">
                                      <Link
                                        to={`/tenders/${b.tender_id}`}
                                        className="text-indigo-600 dark:text-indigo-400 hover:underline font-semibold text-sm line-clamp-1 flex items-center gap-1.5"
                                      >
                                        {b.tender_title}
                                      </Link>
                                    </td>
                                    <td className="table-cell text-xs text-surface-500 dark:text-navy-400">
                                      {b.tender_department || "General Procurement"}
                                    </td>
                                    <td className="table-cell text-xs font-data font-bold text-surface-700 dark:text-navy-200">
                                      {b.bid_amount.toLocaleString()}
                                    </td>
                                    <td className="table-cell text-xs font-data text-surface-500 dark:text-navy-400">
                                      {b.submission_date ? new Date(b.submission_date).toLocaleDateString("en-GB") : "—"}
                                    </td>
                                    <td className="table-cell">
                                      {b.is_winner ? (
                                        <span className="text-[11px] bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300 border border-emerald-300/40 px-2 py-0.5 rounded-full font-bold inline-flex items-center gap-1">
                                          <CheckCircle2 size={10} /> Winner
                                        </span>
                                      ) : (
                                        <span className="text-[11px] bg-surface-100 text-surface-600 dark:bg-navy-800 dark:text-navy-300 px-2 py-0.5 rounded-full font-semibold">
                                          Bidder
                                        </span>
                                      )}
                                    </td>
                                    <td className="table-cell pr-5 text-right">
                                      {b.risk_category ? (
                                        <RiskBadge level={b.risk_category as RiskCategory} score={b.risk_score} size="sm" />
                                      ) : (
                                        <span className="text-xs text-surface-400">—</span>
                                      )}
                                    </td>
                                  </tr>
                                ))}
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
              /* ── Flat Audit Table View with Category Column ── */
              <div className="overflow-x-auto">
                <table className="w-full min-w-[650px]">
                  <thead>
                    <tr>
                      <th className="table-header pl-5">Category</th>
                      <th className="table-header">Tender Reference</th>
                      <th className="table-header">Bid Value</th>
                      <th className="table-header">Submitted</th>
                      <th className="table-header">Outcome</th>
                      <th className="table-header pr-5 text-right">Assessed Risk</th>
                    </tr>
                  </thead>
                  <motion.tbody variants={staggerContainer} initial="hidden" animate="visible">
                    {filteredBids.map((b, i) => {
                      const meta = CATEGORY_META[b.categoryKey] || CATEGORY_META.other;
                      const Icon = meta.icon;
                      return (
                        <motion.tr
                          key={b.bid_id}
                          custom={i}
                          variants={rowVariants}
                          className="hover:bg-indigo-500/5 dark:hover:bg-navy-700/40 transition-colors"
                        >
                          <td className="table-cell pl-5">
                            <span
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold border"
                              style={{
                                backgroundColor: `${meta.color}15`,
                                color: meta.color,
                                borderColor: `${meta.color}30`,
                              }}
                            >
                              <Icon size={11} /> {meta.label}
                            </span>
                          </td>
                          <td className="table-cell">
                            <Link
                              to={`/tenders/${b.tender_id}`}
                              className="text-indigo-600 dark:text-indigo-400 hover:underline font-semibold text-sm line-clamp-1"
                            >
                              {b.tender_title}
                            </Link>
                            {b.tender_department && (
                              <span className="text-[11px] text-surface-400 block">{b.tender_department}</span>
                            )}
                          </td>
                          <td className="table-cell text-xs font-data font-bold text-surface-700 dark:text-navy-200">
                            {b.bid_amount.toLocaleString()}
                          </td>
                          <td className="table-cell text-xs font-data text-surface-500 dark:text-navy-400">
                            {b.submission_date ? new Date(b.submission_date).toLocaleDateString("en-GB") : "—"}
                          </td>
                          <td className="table-cell">
                            {b.is_winner ? (
                              <span className="text-[11px] bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300 border border-emerald-300/40 px-2 py-0.5 rounded-full font-bold inline-flex items-center gap-1">
                                <CheckCircle2 size={10} /> Winner
                              </span>
                            ) : (
                              <span className="text-[11px] bg-surface-100 text-surface-600 dark:bg-navy-800 dark:text-navy-300 px-2 py-0.5 rounded-full font-semibold">
                                Bidder
                              </span>
                            )}
                          </td>
                          <td className="table-cell pr-5 text-right">
                            {b.risk_category ? (
                              <RiskBadge level={b.risk_category as RiskCategory} score={b.risk_score} size="sm" />
                            ) : (
                              <span className="text-xs text-surface-400">—</span>
                            )}
                          </td>
                        </motion.tr>
                      );
                    })}
                  </motion.tbody>
                </table>
              </div>
            )}
          </motion.div>
        </div>

        {/* Right column: Tender Similarity + Collusion Network + List */}
        <div className="space-y-6">
          {/* Tender Document Similarity Detection */}
          {similarTenders.length > 0 && (
            <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated p-5 backdrop-blur-md">
              <div className="flex items-center justify-between gap-2 mb-4">
                <div className="flex items-center gap-2">
                  <div className="p-1.5 rounded-lg bg-amber-500/10 text-amber-500">
                    <FileText size={15} />
                  </div>
                  <div>
                    <h3 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wider">
                      Tender Document Similarity
                    </h3>
                    <p className="text-[11px] text-surface-500 dark:text-navy-400">
                      TF-IDF cosine similarity analysis
                    </p>
                  </div>
                </div>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-500 border border-amber-500/20">
                  {similarTenders.length} similar {similarTenders.length === 1 ? 'pair' : 'pairs'}
                </span>
              </div>

              <div className="space-y-2.5 max-h-80 overflow-y-auto scrollbar-thin scrollbar-thumb-navy-700">
                {similarTenders.map((sim, idx) => (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: idx * 0.05 }}
                    className={`p-3 rounded-xl border ${
                      sim.is_duplicate_suspect 
                        ? 'border-rose-300 dark:border-rose-800/60 bg-rose-50/50 dark:bg-rose-950/20' 
                        : 'border-amber-200 dark:border-amber-800/40 bg-amber-50/30 dark:bg-amber-950/10'
                    } hover:shadow-md transition-all`}
                  >
                    <div className="flex items-start justify-between gap-3 mb-2">
                      <div className="flex-1 min-w-0">
                        <Link
                          to={`/tenders/${sim.tender_id}`}
                          className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline line-clamp-2"
                        >
                          {sim.tender_title}
                        </Link>
                        {sim.department && (
                          <p className="text-[10px] text-surface-500 dark:text-navy-400 mt-0.5">
                            {sim.department}
                          </p>
                        )}
                      </div>
                      <div className="text-right flex-shrink-0">
                        <div className={`text-sm font-black font-mono ${
                          sim.is_duplicate_suspect ? 'text-rose-600 dark:text-rose-400' : 'text-amber-600 dark:text-amber-400'
                        }`}>
                          {(sim.similarity_score * 100).toFixed(1)}%
                        </div>
                        <p className="text-[9px] text-surface-400 uppercase">similarity</p>
                      </div>
                    </div>
                    
                    {sim.is_duplicate_suspect && (
                      <div className="flex items-center gap-1.5 mb-2">
                        <AlertTriangle size={11} className="text-rose-500" />
                        <span className="text-[10px] font-bold text-rose-600 dark:text-rose-400 uppercase">
                          Potential Duplicate
                        </span>
                      </div>
                    )}
                    
                    {sim.common_terms.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-2">
                        {sim.common_terms.slice(0, 5).map((term, i) => (
                          <span
                            key={i}
                            className="text-[10px] px-2 py-0.5 rounded-full bg-surface-100 dark:bg-navy-800 text-surface-600 dark:text-navy-300 font-mono"
                          >
                            {term}
                          </span>
                        ))}
                      </div>
                    )}
                  </motion.div>
                ))}
              </div>

              <div className="mt-3 pt-3 border-t border-surface-100 dark:border-navy-700/60">
                <p className="text-[11px] text-surface-500 dark:text-navy-400 leading-relaxed">
                  <strong>Note:</strong> High similarity scores (≥85%) may indicate duplicate tenders, 
                  copy-paste specifications, or coordinated bidding patterns requiring investigation.
                </p>
              </div>
            </motion.div>
          )}

          <motion.div variants={fadeUp} initial="hidden" animate="visible">
            <RelationshipNetwork selfId={vendorId} selfName={vendor.name} relationships={rels} />
          </motion.div>

          {/* Flagged links list */}
          <motion.div variants={fadeUp} initial="hidden" animate="visible" className="card-elevated backdrop-blur-md">
            <h3 className="text-[11px] font-bold text-surface-400 dark:text-navy-400 uppercase tracking-widest mb-3 flex items-center gap-1.5">
              <AlertTriangle size={14} className="text-amber-500" /> Detected Relationships
            </h3>

            {rels.length === 0 ? (
              <EmptyState
                preset="noRelations"
                title="No flagged collusion links"
                description="Zero shared directors, addresses, or suspicious co-bidding patterns found."
              />
            ) : (
              <div className="space-y-2.5">
                {rels.map((r, i) => {
                  const meta = REL_META[r.relationship_type] ?? { label: r.relationship_type, color: "#94A3B8" };
                  return (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, x: 8 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.05 }}
                      className="p-3 rounded-xl border border-surface-100 dark:border-navy-700/70 hover:border-indigo-400 dark:hover:border-indigo-600 transition-colors flex items-center justify-between gap-3 bg-surface-50/50 dark:bg-navy-800/40"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: meta.color }} />
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-surface-800 dark:text-navy-100">{meta.label}</p>
                          <Link
                            to={`/vendors/${r.vendor_a_id === vendorId ? r.vendor_b_id : r.vendor_a_id}`}
                            className="text-[11px] text-indigo-600 dark:text-indigo-400 hover:underline truncate block"
                          >
                            {r.other_vendor_name ?? `Vendor #${r.vendor_a_id === vendorId ? r.vendor_b_id : r.vendor_a_id}`}
                          </Link>
                        </div>
                      </div>
                      <div className="text-right flex-shrink-0">
                        <span className="text-xs font-extrabold font-data" style={{ color: meta.color }}>
                          {(r.confidence_score * 100).toFixed(0)}%
                        </span>
                        <p className="text-[9px] text-surface-400 uppercase">confidence</p>
                      </div>
                    </motion.div>
                  );
                })}
              </div>
            )}
          </motion.div>
        </div>
      </div>
    </div>
  );
}
