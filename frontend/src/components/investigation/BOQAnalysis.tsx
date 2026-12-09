import { motion } from "framer-motion";
import { AlertTriangle, TrendingUp, TrendingDown, Minus, FileSpreadsheet } from "lucide-react";

export interface BOQItem {
  item_code: string;
  item_description: string;
  unit?: string;
  benchmark_price: number;
  currency: string;
  vendors: BOQVendorQuote[];
  avg_deviation_pct?: number;
  outlier_count?: number;
}

export interface BOQVendorQuote {
  vendor_id: number;
  vendor_name: string;
  unit_price: number;
  pct_deviation: number;
  is_outlier: boolean;
  rank?: number;
}

export interface BOQAnalysisData {
  available: boolean;
  tender_id: number;
  item_count: number;
  vendor_count: number;
  boq_risk_score: number;
  findings: string[];
  items: BOQItem[];
  summary?: {
    total_outliers: number;
    max_deviation_pct: number;
    suspicious_items: number;
  };
}

interface BOQAnalysisProps {
  data: BOQAnalysisData | null;
  loading?: boolean;
}

export default function BOQAnalysis({ data, loading }: BOQAnalysisProps) {
  if (loading) {
    return (
      <div className="space-y-3">
        <div className="h-16 bg-surface-200 dark:bg-navy-800 rounded-xl animate-pulse" />
        <div className="h-64 bg-surface-200 dark:bg-navy-800 rounded-xl animate-pulse" />
      </div>
    );
  }

  if (!data || !data.available) {
    return (
      <div className="card-elevated text-center py-12">
        <FileSpreadsheet size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          Bill of Quantities (BOQ) data not available for this tender.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          Upload BOQ data via Data Upload page to enable line-item price analysis.
        </p>
      </div>
    );
  }

  const hasOutliers = data.items.some(item => item.vendors.some(v => v.is_outlier));
  const riskLevel = data.boq_risk_score >= 70 ? "critical" : data.boq_risk_score >= 50 ? "high" : data.boq_risk_score >= 30 ? "medium" : "low";

  const riskColorClass = {
    critical: "text-rose-600 dark:text-rose-400",
    high: "text-orange-600 dark:text-orange-400",
    medium: "text-amber-600 dark:text-amber-400",
    low: "text-emerald-600 dark:text-emerald-400",
  }[riskLevel];

  return (
    <div className="space-y-5">
      {/* Summary Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="card-elevated p-5 backdrop-blur-md"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <FileSpreadsheet size={18} className="text-indigo-500" />
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Bill of Quantities (BOQ) Price Analysis
              </h3>
            </div>
            <p className="text-xs text-surface-500 dark:text-navy-400">
              Line-item price comparison across {data.vendor_count} vendor quotes for {data.item_count} items
            </p>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-center">
              <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">BOQ Risk</p>
              <p className={`text-2xl font-black font-mono ${riskColorClass} mt-1`}>
                {data.boq_risk_score}/100
              </p>
            </div>
            {data.summary && (
              <div className="text-center">
                <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">Outliers</p>
                <p className="text-2xl font-black font-mono text-rose-600 dark:text-rose-400 mt-1">
                  {data.summary.total_outliers}
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Risk Findings */}
        {data.findings && data.findings.length > 0 && (
          <div className="mt-4 pt-4 border-t border-surface-200 dark:border-navy-700 space-y-2">
            <p className="text-xs font-bold text-amber-600 dark:text-amber-400 uppercase tracking-wide flex items-center gap-1.5">
              <AlertTriangle size={13} />
              Investigation Findings ({data.findings.length})
            </p>
            <div className="space-y-1.5">
              {data.findings.map((finding, idx) => (
                <motion.div
                  key={idx}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: idx * 0.05 }}
                  className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-xs text-amber-700 dark:text-amber-300"
                >
                  <span className="font-semibold">• </span>
                  {finding}
                </motion.div>
              ))}
            </div>
          </div>
        )}
      </motion.div>

      {/* Line-Item Comparison Table */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="card-elevated overflow-hidden backdrop-blur-md"
      >
        <div className="p-4 border-b border-surface-200 dark:border-navy-700">
          <h4 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wide">
            Item-by-Item Price Comparison
          </h4>
          <p className="text-[11px] text-surface-500 dark:text-navy-400 mt-0.5">
            Benchmark prices vs vendor quotes with deviation percentages
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-surface-200 dark:border-navy-700 bg-surface-50/50 dark:bg-navy-800/30">
                <th className="text-left py-3 px-4 font-bold text-surface-700 dark:text-navy-200">
                  Item Description
                </th>
                <th className="text-center py-3 px-4 font-bold text-surface-700 dark:text-navy-200">
                  Benchmark
                </th>
                <th className="text-left py-3 px-4 font-bold text-surface-700 dark:text-navy-200">
                  Vendor Quotes & Deviations
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-100 dark:divide-navy-800">
              {data.items.map((item, idx) => {
                const hasItemOutliers = item.vendors.some(v => v.is_outlier);
                return (
                  <motion.tr
                    key={item.item_code}
                    initial={{ opacity: 0, y: 5 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: idx * 0.03 }}
                    className={`hover:bg-surface-50/50 dark:hover:bg-navy-800/50 transition-colors ${
                      hasItemOutliers ? "bg-rose-500/5" : ""
                    }`}
                  >
                    {/* Item Description */}
                    <td className="py-3 px-4 align-top">
                      <div className="space-y-1">
                        <p className="font-semibold text-surface-900 dark:text-white leading-tight">
                          {item.item_description}
                        </p>
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono text-surface-400 dark:text-navy-500">
                            Code: {item.item_code}
                          </span>
                          {item.unit && (
                            <>
                              <span className="text-surface-300 dark:text-navy-700">•</span>
                              <span className="text-[10px] text-surface-500 dark:text-navy-400">
                                Unit: {item.unit}
                              </span>
                            </>
                          )}
                        </div>
                        {hasItemOutliers && (
                          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-600 dark:text-rose-400 border border-rose-500/30">
                            <AlertTriangle size={10} />
                            Price Outliers Detected
                          </span>
                        )}
                      </div>
                    </td>

                    {/* Benchmark Price */}
                    <td className="py-3 px-4 text-center align-top">
                      <div className="inline-block px-3 py-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20">
                        <p className="text-[10px] text-indigo-600 dark:text-indigo-400 uppercase font-semibold">
                          Benchmark
                        </p>
                        <p className="font-mono font-bold text-surface-900 dark:text-white mt-0.5">
                          {item.currency} {item.benchmark_price.toLocaleString()}
                        </p>
                      </div>
                    </td>

                    {/* Vendor Quotes */}
                    <td className="py-3 px-4 align-top">
                      <div className="flex flex-wrap gap-2">
                        {item.vendors
                          .sort((a, b) => a.unit_price - b.unit_price)
                          .map((vendor, vIdx) => {
                            const deviation = vendor.pct_deviation;
                            const isLowest = vIdx === 0;
                            const isHighest = vIdx === item.vendors.length - 1;
                            
                            let bgColor = "bg-surface-100 dark:bg-navy-800 border-surface-200 dark:border-navy-700";
                            let textColor = "text-surface-800 dark:text-navy-200";
                            let icon = <Minus size={11} className="text-surface-400" />;

                            if (vendor.is_outlier) {
                              bgColor = "bg-rose-500/15 border-rose-500/40";
                              textColor = "text-rose-700 dark:text-rose-300";
                              icon = deviation > 0 
                                ? <TrendingUp size={11} className="text-rose-500" />
                                : <TrendingDown size={11} className="text-rose-500" />;
                            } else if (isLowest) {
                              bgColor = "bg-emerald-500/10 border-emerald-500/30";
                              textColor = "text-emerald-700 dark:text-emerald-300";
                              icon = <TrendingDown size={11} className="text-emerald-500" />;
                            } else if (Math.abs(deviation) > 20) {
                              bgColor = "bg-amber-500/10 border-amber-500/30";
                              textColor = "text-amber-700 dark:text-amber-300";
                              icon = deviation > 0
                                ? <TrendingUp size={11} className="text-amber-500" />
                                : <TrendingDown size={11} className="text-amber-500" />;
                            }

                            return (
                              <motion.div
                                key={vendor.vendor_id}
                                initial={{ opacity: 0, scale: 0.95 }}
                                animate={{ opacity: 1, scale: 1 }}
                                transition={{ delay: vIdx * 0.02 }}
                                className={`px-2.5 py-2 rounded-lg border ${bgColor} ${textColor} min-w-[140px]`}
                              >
                                <div className="flex items-center justify-between gap-2 mb-1">
                                  <p className="text-[10px] font-semibold truncate">
                                    {vendor.vendor_name}
                                  </p>
                                  {isLowest && (
                                    <span className="text-[9px] font-bold px-1 py-0.5 rounded bg-emerald-500/20 text-emerald-600 dark:text-emerald-400">
                                      LOWEST
                                    </span>
                                  )}
                                </div>
                                <p className="font-mono font-bold text-sm">
                                  {item.currency} {vendor.unit_price.toLocaleString()}
                                </p>
                                <div className="flex items-center gap-1 mt-1">
                                  {icon}
                                  <span className="text-[10px] font-bold font-mono">
                                    {deviation >= 0 ? "+" : ""}{deviation}%
                                  </span>
                                  <span className="text-[9px] opacity-70">vs benchmark</span>
                                </div>
                              </motion.div>
                            );
                          })}
                      </div>

                      {/* Item-level statistics */}
                      {item.avg_deviation_pct !== undefined && (
                        <div className="mt-2 pt-2 border-t border-surface-200/50 dark:border-navy-700/50">
                          <p className="text-[10px] text-surface-500 dark:text-navy-400">
                            Avg deviation: <span className="font-mono font-semibold">{item.avg_deviation_pct.toFixed(1)}%</span>
                            {item.outlier_count !== undefined && item.outlier_count > 0 && (
                              <> • <span className="text-rose-500 font-semibold">{item.outlier_count} outlier(s)</span></>
                            )}
                          </p>
                        </div>
                      )}
                    </td>
                  </motion.tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </motion.div>

      {/* Summary Statistics */}
      {data.summary && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="grid grid-cols-1 sm:grid-cols-3 gap-3"
        >
          <div className="card p-4 text-center">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Total Outliers
            </p>
            <p className="text-2xl font-black font-mono text-rose-600 dark:text-rose-400 mt-2">
              {data.summary.total_outliers}
            </p>
          </div>
          <div className="card p-4 text-center">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Max Deviation
            </p>
            <p className="text-2xl font-black font-mono text-amber-600 dark:text-amber-400 mt-2">
              {data.summary.max_deviation_pct.toFixed(1)}%
            </p>
          </div>
          <div className="card p-4 text-center">
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold">
              Suspicious Items
            </p>
            <p className="text-2xl font-black font-mono text-orange-600 dark:text-orange-400 mt-2">
              {data.summary.suspicious_items}
            </p>
          </div>
        </motion.div>
      )}

      {/* Disclaimer */}
      <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 text-[11px] text-surface-500 dark:text-navy-400">
        <strong>Analysis Note:</strong> Price outliers may have legitimate explanations including quality variations, delivery terms, warranty coverage, or regional pricing differences. BOQ analysis provides triage signals for detailed investigation.
      </div>
    </div>
  );
}
