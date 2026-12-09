import { useState, useMemo } from "react";
import { motion } from "framer-motion";
import {
  FileText, TrendingUp, Users, AlertTriangle, Calendar,
  CheckCircle, XCircle, ArrowRight, Download, Share2,
  Link2, Building2, DollarSign, Scale
} from "lucide-react";
import { Link } from "react-router-dom";

export interface CaseData {
  tender_id: number;
  title: string;
  department: string;
  estimated_value: number;
  currency: string;
  risk_score: number;
  risk_category: "low" | "medium" | "high" | "critical";
  status: string;
  winner_vendor?: string;
  winner_vendor_id?: number;
  bid_count: number;
  flagged_relationships: number;
  common_patterns?: string[];
  evidence_summary?: {
    price_anomaly_score?: number;
    relationship_score?: number;
    rotation_score?: number;
    cover_bidding_score?: number;
  };
  investigation_notes?: string;
  created_at: string;
  awarded_at?: string;
}

interface ComparativeReportProps {
  cases: CaseData[];
  onRemoveCase?: (tenderId: number) => void;
  onExport?: () => void;
}

export default function ComparativeReport({ cases, onRemoveCase, onExport }: ComparativeReportProps) {
  const [selectedMetric, setSelectedMetric] = useState<"risk" | "value" | "relationships">("risk");

  // Cross-case pattern analysis
  const patterns = useMemo(() => {
    const commonVendors = new Map<string, number[]>();
    const commonDepartments = new Map<string, number>();
    const riskDistribution = { low: 0, medium: 0, high: 0, critical: 0 };

    cases.forEach(c => {
      // Vendor tracking
      if (c.winner_vendor) {
        if (!commonVendors.has(c.winner_vendor)) {
          commonVendors.set(c.winner_vendor, []);
        }
        commonVendors.get(c.winner_vendor)!.push(c.tender_id);
      }

      // Department tracking
      commonDepartments.set(c.department, (commonDepartments.get(c.department) || 0) + 1);

      // Risk distribution
      riskDistribution[c.risk_category]++;
    });

    // Find vendors appearing in multiple cases
    const repeatedVendors = Array.from(commonVendors.entries())
      .filter(([_, tenderIds]) => tenderIds.length > 1)
      .map(([vendor, tenderIds]) => ({ vendor, count: tenderIds.length, tenderIds }));

    // Find most affected departments
    const topDepartments = Array.from(commonDepartments.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3);

    return {
      repeatedVendors,
      topDepartments,
      riskDistribution,
      totalValue: cases.reduce((sum, c) => sum + c.estimated_value, 0),
      avgRiskScore: cases.reduce((sum, c) => sum + c.risk_score, 0) / cases.length,
      totalRelationships: cases.reduce((sum, c) => sum + c.flagged_relationships, 0),
    };
  }, [cases]);

  if (cases.length === 0) {
    return (
      <div className="card-elevated text-center py-12">
        <FileText size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          No cases selected for comparison.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          Select 2 or more cases from the investigation queue to generate a comparative report.
        </p>
      </div>
    );
  }

  if (cases.length === 1) {
    return (
      <div className="card-elevated text-center py-12">
        <AlertTriangle size={40} className="mx-auto text-amber-500 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          Add at least one more case to enable comparison.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          Currently viewing: 1 case
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="card-elevated p-5 backdrop-blur-md">
        <div className="flex items-center justify-between gap-4 mb-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Scale size={18} className="text-indigo-500" />
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Comparative Investigation Report
              </h3>
            </div>
            <p className="text-xs text-surface-500 dark:text-navy-400">
              Analyzing patterns across {cases.length} selected cases
            </p>
          </div>

          <div className="flex items-center gap-2">
            {onExport && (
              <motion.button
                whileTap={{ scale: 0.95 }}
                onClick={onExport}
                className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
              >
                <Download size={13} />
                Export Report
              </motion.button>
            )}
          </div>
        </div>

        {/* Summary Metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Total Value
            </p>
            <p className="text-lg font-black font-mono text-indigo-600 dark:text-indigo-400">
              ${(patterns.totalValue / 1e6).toFixed(1)}M
            </p>
          </div>

          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Avg Risk Score
            </p>
            <p className="text-lg font-black font-mono text-rose-600 dark:text-rose-400">
              {(patterns.avgRiskScore * 100).toFixed(1)}
            </p>
          </div>

          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Flagged Links
            </p>
            <p className="text-lg font-black font-mono text-amber-600 dark:text-amber-400">
              {patterns.totalRelationships}
            </p>
          </div>

          <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Cases
            </p>
            <p className="text-lg font-black font-mono text-purple-600 dark:text-purple-400">
              {cases.length}
            </p>
          </div>
        </div>
      </div>

      {/* Pattern Analysis */}
      {(patterns.repeatedVendors.length > 0 || patterns.topDepartments.length > 0) && (
        <div className="card-elevated p-5 backdrop-blur-md">
          <div className="flex items-center gap-2 mb-4">
            <TrendingUp size={16} className="text-amber-500" />
            <h4 className="text-sm font-bold text-surface-900 dark:text-white">
              Cross-Case Pattern Analysis
            </h4>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Repeated Vendors */}
            {patterns.repeatedVendors.length > 0 && (
              <div className="p-4 rounded-xl bg-rose-500/5 border border-rose-500/20">
                <div className="flex items-center gap-2 mb-3">
                  <AlertTriangle size={14} className="text-rose-600 dark:text-rose-400" />
                  <p className="text-xs font-bold text-rose-600 dark:text-rose-400 uppercase">
                    Vendors in Multiple Cases
                  </p>
                </div>
                <div className="space-y-2">
                  {patterns.repeatedVendors.map((v, idx) => (
                    <div key={idx} className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-surface-900 dark:text-white truncate">
                        {v.vendor}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-600 dark:text-rose-400 font-bold text-[10px]">
                        {v.count} cases
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Top Departments */}
            {patterns.topDepartments.length > 0 && (
              <div className="p-4 rounded-xl bg-indigo-500/5 border border-indigo-500/20">
                <div className="flex items-center gap-2 mb-3">
                  <Building2 size={14} className="text-indigo-600 dark:text-indigo-400" />
                  <p className="text-xs font-bold text-indigo-600 dark:text-indigo-400 uppercase">
                    Most Affected Departments
                  </p>
                </div>
                <div className="space-y-2">
                  {patterns.topDepartments.map(([dept, count], idx) => (
                    <div key={idx} className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-surface-900 dark:text-white truncate">
                        {dept}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 font-bold text-[10px]">
                        {count} case{count !== 1 ? 's' : ''}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Case Comparison Table */}
      <div className="card-elevated overflow-hidden backdrop-blur-md">
        <div className="p-4 border-b border-surface-200 dark:border-navy-700">
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-bold text-surface-900 dark:text-white">
              Side-by-Side Case Comparison
            </h4>

            {/* Metric Selector */}
            <div className="flex items-center gap-1 bg-surface-100 dark:bg-navy-800 p-1 rounded-xl">
              {[
                { key: "risk" as const, label: "Risk", icon: AlertTriangle },
                { key: "value" as const, label: "Value", icon: DollarSign },
                { key: "relationships" as const, label: "Links", icon: Users },
              ].map((m) => {
                const Icon = m.icon;
                return (
                  <button
                    key={m.key}
                    onClick={() => setSelectedMetric(m.key)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all flex items-center gap-1 ${
                      selectedMetric === m.key
                        ? "bg-indigo-600 text-white"
                        : "text-surface-600 dark:text-navy-300 hover:bg-surface-200 dark:hover:bg-navy-700"
                    }`}
                  >
                    <Icon size={12} />
                    {m.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-surface-200 dark:border-navy-700 bg-surface-50/50 dark:bg-navy-800/30">
                <th className="text-left py-3 px-4 font-bold text-surface-700 dark:text-navy-200 w-32">
                  Metric
                </th>
                {cases.map((c) => (
                  <th key={c.tender_id} className="text-left py-3 px-4 font-bold text-surface-700 dark:text-navy-200">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate max-w-[180px]">Case #{c.tender_id}</span>
                      {onRemoveCase && (
                        <button
                          onClick={() => onRemoveCase(c.tender_id)}
                          className="p-1 rounded hover:bg-surface-200 dark:hover:bg-navy-700 text-surface-400 hover:text-rose-500"
                          title="Remove from comparison"
                        >
                          <XCircle size={14} />
                        </button>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
              {/* Title */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Title
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4">
                    <Link
                      to={`/tenders/${c.tender_id}`}
                      className="text-indigo-600 dark:text-indigo-400 hover:underline font-medium line-clamp-2"
                    >
                      {c.title}
                    </Link>
                  </td>
                ))}
              </tr>

              {/* Department */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Department
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4 text-surface-700 dark:text-navy-200">
                    {c.department}
                  </td>
                ))}
              </tr>

              {/* Risk Score */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Risk Score
                </td>
                {cases.map((c) => {
                  const score = (c.risk_score * 100).toFixed(1);
                  const colorClass =
                    c.risk_category === "critical"
                      ? "text-rose-600 dark:text-rose-400"
                      : c.risk_category === "high"
                      ? "text-orange-600 dark:text-orange-400"
                      : c.risk_category === "medium"
                      ? "text-amber-600 dark:text-amber-400"
                      : "text-emerald-600 dark:text-emerald-400";
                  return (
                    <td key={c.tender_id} className="py-3 px-4">
                      <span className={`font-mono font-bold text-sm ${colorClass}`}>{score}</span>
                      <span className="text-surface-400 text-[10px] ml-1 uppercase">
                        ({c.risk_category})
                      </span>
                    </td>
                  );
                })}
              </tr>

              {/* Estimated Value */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Estimated Value
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4 font-mono text-surface-900 dark:text-white">
                    {c.currency} {c.estimated_value.toLocaleString()}
                  </td>
                ))}
              </tr>

              {/* Winner */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Winner
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4">
                    {c.winner_vendor && c.winner_vendor_id ? (
                      <Link
                        to={`/vendors/${c.winner_vendor_id}`}
                        className="text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        {c.winner_vendor}
                      </Link>
                    ) : (
                      <span className="text-surface-400 dark:text-navy-500 italic">Not awarded</span>
                    )}
                  </td>
                ))}
              </tr>

              {/* Bid Count */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Bid Count
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4 font-mono font-bold text-surface-900 dark:text-white">
                    {c.bid_count}
                  </td>
                ))}
              </tr>

              {/* Flagged Relationships */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Flagged Relationships
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4">
                    {c.flagged_relationships > 0 ? (
                      <span className="font-mono font-bold text-rose-600 dark:text-rose-400">
                        {c.flagged_relationships}
                      </span>
                    ) : (
                      <span className="text-surface-400 dark:text-navy-500">None</span>
                    )}
                  </td>
                ))}
              </tr>

              {/* Status */}
              <tr className="hover:bg-surface-50/50 dark:hover:bg-navy-800/50">
                <td className="py-3 px-4 font-semibold text-surface-600 dark:text-navy-300">
                  Status
                </td>
                {cases.map((c) => (
                  <td key={c.tender_id} className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-surface-200 dark:bg-navy-700 text-surface-700 dark:text-navy-200">
                      {c.status}
                    </span>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* Investigation Notes Summary */}
      {cases.some((c) => c.investigation_notes) && (
        <div className="card-elevated p-5 backdrop-blur-md">
          <div className="flex items-center gap-2 mb-4">
            <FileText size={16} className="text-indigo-500" />
            <h4 className="text-sm font-bold text-surface-900 dark:text-white">
              Investigation Notes
            </h4>
          </div>
          <div className="space-y-3">
            {cases
              .filter((c) => c.investigation_notes)
              .map((c) => (
                <div
                  key={c.tender_id}
                  className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700"
                >
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-xs font-bold text-indigo-600 dark:text-indigo-400">
                      Case #{c.tender_id}:
                    </span>
                    <Link
                      to={`/tenders/${c.tender_id}`}
                      className="text-xs text-surface-600 dark:text-navy-300 hover:text-indigo-500 truncate max-w-md"
                    >
                      {c.title}
                    </Link>
                  </div>
                  <p className="text-xs text-surface-700 dark:text-navy-200 leading-relaxed">
                    {c.investigation_notes}
                  </p>
                </div>
              ))}
          </div>
        </div>
      )}
    </div>
  );
}
