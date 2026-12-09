import { useMemo } from "react";
import { motion } from "framer-motion";
import {
  LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from "recharts";
import { TrendingUp, TrendingDown, Calendar, Award } from "lucide-react";

export interface BidHistoryData {
  tender_id: number;
  tender_title: string;
  bid_amount: number;
  estimated_value: number;
  bid_date: string;
  is_winner: boolean;
  department: string;
  category: string;
  price_positioning?: number; // % deviation from estimate
}

interface TemporalBiddingChartProps {
  bids: BidHistoryData[];
  vendorName: string;
  currency?: string;
}

interface TimeSeriesPoint {
  period: string;
  win_rate: number;
  total_bids: number;
  wins: number;
  avg_bid_amount: number;
  avg_positioning: number;
}

export default function TemporalBiddingChart({ bids, vendorName, currency = "USD" }: TemporalBiddingChartProps) {
  // Group bids by quarter for time series analysis
  const timeSeriesData = useMemo<TimeSeriesPoint[]>(() => {
    if (bids.length === 0) return [];

    // Group by year-quarter
    const grouped = new Map<string, BidHistoryData[]>();
    
    bids.forEach(bid => {
      const date = new Date(bid.bid_date);
      const year = date.getFullYear();
      const quarter = Math.floor(date.getMonth() / 3) + 1;
      const period = `${year} Q${quarter}`;
      
      if (!grouped.has(period)) {
        grouped.set(period, []);
      }
      grouped.get(period)!.push(bid);
    });

    // Sort periods chronologically
    const sortedPeriods = Array.from(grouped.keys()).sort((a, b) => {
      const [yearA, qA] = a.split(' Q').map(Number);
      const [yearB, qB] = b.split(' Q').map(Number);
      return yearA === yearB ? qA - qB : yearA - yearB;
    });

    // Calculate metrics per period
    return sortedPeriods.map(period => {
      const periodBids = grouped.get(period)!;
      const wins = periodBids.filter(b => b.is_winner).length;
      const total = periodBids.length;
      const avgBid = periodBids.reduce((sum, b) => sum + b.bid_amount, 0) / total;
      
      // Calculate average price positioning (% vs estimate)
      const positioning = periodBids
        .filter(b => b.estimated_value > 0)
        .map(b => ((b.bid_amount - b.estimated_value) / b.estimated_value) * 100);
      const avgPositioning = positioning.length > 0
        ? positioning.reduce((sum, p) => sum + p, 0) / positioning.length
        : 0;

      return {
        period,
        win_rate: (wins / total) * 100,
        total_bids: total,
        wins,
        avg_bid_amount: avgBid,
        avg_positioning: avgPositioning,
      };
    });
  }, [bids]);

  // Calculate overall trends
  const overallStats = useMemo(() => {
    if (timeSeriesData.length === 0) return null;

    const totalBids = timeSeriesData.reduce((sum, d) => sum + d.total_bids, 0);
    const totalWins = timeSeriesData.reduce((sum, d) => sum + d.wins, 0);
    const overallWinRate = (totalWins / totalBids) * 100;

    // Trend analysis (comparing first half vs second half)
    const midpoint = Math.floor(timeSeriesData.length / 2);
    const firstHalf = timeSeriesData.slice(0, midpoint);
    const secondHalf = timeSeriesData.slice(midpoint);

    const firstHalfWinRate = firstHalf.reduce((sum, d) => sum + d.win_rate, 0) / firstHalf.length;
    const secondHalfWinRate = secondHalf.reduce((sum, d) => sum + d.win_rate, 0) / secondHalf.length;
    const winRateTrend = secondHalfWinRate - firstHalfWinRate;

    return {
      totalBids,
      totalWins,
      overallWinRate,
      winRateTrend,
      isImproving: winRateTrend > 5,
      isDeclining: winRateTrend < -5,
    };
  }, [timeSeriesData]);

  // Bidding frequency by department
  const departmentFrequency = useMemo(() => {
    const freq = new Map<string, number>();
    bids.forEach(bid => {
      const dept = bid.department || "Unknown";
      freq.set(dept, (freq.get(dept) || 0) + 1);
    });
    return Array.from(freq.entries())
      .map(([department, count]) => ({ department, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8);
  }, [bids]);

  if (bids.length === 0) {
    return (
      <div className="card-elevated text-center py-12">
        <Calendar size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          No bidding history available for temporal analysis.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Summary Stats */}
      {overallStats && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="card p-4"
          >
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Total Bids
            </p>
            <p className="text-2xl font-black font-mono text-indigo-600 dark:text-indigo-400">
              {overallStats.totalBids}
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 }}
            className="card p-4"
          >
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Tender Wins
            </p>
            <p className="text-2xl font-black font-mono text-emerald-600 dark:text-emerald-400">
              {overallStats.totalWins}
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="card p-4"
          >
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Win Rate
            </p>
            <p className="text-2xl font-black font-mono text-purple-600 dark:text-purple-400">
              {overallStats.overallWinRate.toFixed(1)}%
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 }}
            className={`card p-4 ${
              overallStats.isImproving
                ? "border-emerald-500/30 bg-emerald-500/5"
                : overallStats.isDeclining
                ? "border-rose-500/30 bg-rose-500/5"
                : ""
            }`}
          >
            <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
              Trend
            </p>
            <div className="flex items-center gap-2">
              {overallStats.isImproving ? (
                <>
                  <TrendingUp size={20} className="text-emerald-500" />
                  <p className="text-2xl font-black font-mono text-emerald-600 dark:text-emerald-400">
                    +{overallStats.winRateTrend.toFixed(1)}%
                  </p>
                </>
              ) : overallStats.isDeclining ? (
                <>
                  <TrendingDown size={20} className="text-rose-500" />
                  <p className="text-2xl font-black font-mono text-rose-600 dark:text-rose-400">
                    {overallStats.winRateTrend.toFixed(1)}%
                  </p>
                </>
              ) : (
                <p className="text-2xl font-black font-mono text-surface-600 dark:text-navy-400">
                  Stable
                </p>
              )}
            </div>
          </motion.div>
        </div>
      )}

      {/* Win Rate Over Time Chart */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="card-elevated p-5"
      >
        <div className="mb-4">
          <h3 className="text-sm font-bold text-surface-900 dark:text-white flex items-center gap-2">
            <Award size={16} className="text-indigo-500" />
            Win Rate Evolution Over Time
          </h3>
          <p className="text-xs text-surface-500 dark:text-navy-400 mt-1">
            Quarterly win rate percentage and bidding frequency for {vendorName}
          </p>
        </div>

        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={timeSeriesData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" opacity={0.3} />
            <XAxis
              dataKey="period"
              tick={{ fontSize: 11, fill: "#6B7280" }}
              stroke="#9CA3AF"
            />
            <YAxis
              yAxisId="left"
              tick={{ fontSize: 11, fill: "#6B7280" }}
              stroke="#9CA3AF"
              label={{ value: "Win Rate (%)", angle: -90, position: "insideLeft", fontSize: 11 }}
            />
            <YAxis
              yAxisId="right"
              orientation="right"
              tick={{ fontSize: 11, fill: "#6B7280" }}
              stroke="#9CA3AF"
              label={{ value: "Bid Count", angle: 90, position: "insideRight", fontSize: 11 }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "rgba(255, 255, 255, 0.95)",
                border: "1px solid #E5E7EB",
                borderRadius: "8px",
                fontSize: "12px",
              }}
              formatter={(value: any, name: string) => {
                if (name === "win_rate") return [`${Number(value).toFixed(1)}%`, "Win Rate"];
                if (name === "total_bids") return [value, "Total Bids"];
                return [value, name];
              }}
            />
            <Legend wrapperStyle={{ fontSize: "11px", paddingTop: "10px" }} />
            <Line
              yAxisId="left"
              type="monotone"
              dataKey="win_rate"
              stroke="#8B5CF6"
              strokeWidth={3}
              dot={{ fill: "#8B5CF6", r: 4 }}
              activeDot={{ r: 6 }}
              name="Win Rate"
            />
            <Line
              yAxisId="right"
              type="monotone"
              dataKey="total_bids"
              stroke="#6366F1"
              strokeWidth={2}
              strokeDasharray="5 5"
              dot={{ fill: "#6366F1", r: 3 }}
              name="Bid Count"
            />
          </LineChart>
        </ResponsiveContainer>
      </motion.div>

      {/* Price Positioning Trend */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
        className="card-elevated p-5"
      >
        <div className="mb-4">
          <h3 className="text-sm font-bold text-surface-900 dark:text-white">
            Competitive Price Positioning
          </h3>
          <p className="text-xs text-surface-500 dark:text-navy-400 mt-1">
            Average bid deviation from tender estimates (negative = below estimate)
          </p>
        </div>

        <ResponsiveContainer width="100%" height={240}>
          <AreaChart data={timeSeriesData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" opacity={0.3} />
            <XAxis
              dataKey="period"
              tick={{ fontSize: 11, fill: "#6B7280" }}
              stroke="#9CA3AF"
            />
            <YAxis
              tick={{ fontSize: 11, fill: "#6B7280" }}
              stroke="#9CA3AF"
              label={{ value: "% vs Estimate", angle: -90, position: "insideLeft", fontSize: 11 }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "rgba(255, 255, 255, 0.95)",
                border: "1px solid #E5E7EB",
                borderRadius: "8px",
                fontSize: "12px",
              }}
              formatter={(value: any) => [`${Number(value).toFixed(1)}%`, "Avg Positioning"]}
            />
            <Area
              type="monotone"
              dataKey="avg_positioning"
              stroke="#10B981"
              fill="#10B981"
              fillOpacity={0.2}
              strokeWidth={2}
            />
          </AreaChart>
        </ResponsiveContainer>
      </motion.div>

      {/* Department Bidding Frequency */}
      {departmentFrequency.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
          className="card-elevated p-5"
        >
          <div className="mb-4">
            <h3 className="text-sm font-bold text-surface-900 dark:text-white">
              Bidding Frequency by Department
            </h3>
            <p className="text-xs text-surface-500 dark:text-navy-400 mt-1">
              Distribution of bids across government departments
            </p>
          </div>

          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={departmentFrequency} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" opacity={0.3} />
              <XAxis type="number" tick={{ fontSize: 11, fill: "#6B7280" }} stroke="#9CA3AF" />
              <YAxis
                type="category"
                dataKey="department"
                tick={{ fontSize: 10, fill: "#6B7280" }}
                stroke="#9CA3AF"
                width={150}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "rgba(255, 255, 255, 0.95)",
                  border: "1px solid #E5E7EB",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
                formatter={(value: any) => [value, "Bid Count"]}
              />
              <Bar dataKey="count" fill="#6366F1" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </motion.div>
      )}

      {/* Insights Summary */}
      <div className="p-4 rounded-xl bg-indigo-500/5 border border-indigo-500/20 text-xs text-surface-700 dark:text-navy-200">
        <strong className="text-indigo-600 dark:text-indigo-400">Temporal Analysis Insights:</strong>
        <ul className="mt-2 space-y-1 ml-4 list-disc">
          <li>
            {vendorName} has submitted {overallStats?.totalBids} bids over {timeSeriesData.length} quarters
          </li>
          {overallStats?.isImproving && (
            <li className="text-emerald-600 dark:text-emerald-400">
              Win rate trending upward (+{overallStats.winRateTrend.toFixed(1)}% improvement)
            </li>
          )}
          {overallStats?.isDeclining && (
            <li className="text-rose-600 dark:text-rose-400">
              Win rate trending downward ({overallStats.winRateTrend.toFixed(1)}% decline)
            </li>
          )}
          {departmentFrequency.length > 0 && (
            <li>
              Most active in {departmentFrequency[0].department} ({departmentFrequency[0].count} bids)
            </li>
          )}
        </ul>
      </div>
    </div>
  );
}
