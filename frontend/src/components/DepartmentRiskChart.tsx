import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from "recharts";
import { motion } from "framer-motion";
import type { TenderListItem } from "@/types";
import { fadeUp } from "@/lib/motion";

interface Props { tenders: TenderListItem[] }

function buildData(tenders: TenderListItem[]) {
  const map: Record<string, { total: number; scoreSum: number }> = {};
  for (const t of tenders) {
    const dept = t.department ?? "Unknown";
    if (!map[dept]) map[dept] = { total: 0, scoreSum: 0 };
    map[dept].total++;
    map[dept].scoreSum += (t.risk_score ?? 0) * 100;
  }
  return Object.entries(map)
    .map(([dept, { total, scoreSum }]) => ({
      dept: dept.length > 24 ? dept.slice(0, 24) + "…" : dept,
      avgScore: total > 0 ? parseFloat((scoreSum / total).toFixed(1)) : 0,
      total,
    }))
    .sort((a, b) => b.avgScore - a.avgScore)
    .slice(0, 8);
}

function barFill(score: number) {
  if (score >= 76) return "#EF4444";
  if (score >= 51) return "#F97316";
  if (score >= 26) return "#F59E0B";
  return "#10B981";
}

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-white dark:bg-navy-800 border border-surface-200 dark:border-navy-700
                    rounded-xl shadow-card-md px-3 py-2 text-sm">
      <p className="font-bold text-surface-700 dark:text-navy-200 max-w-[200px]">{label}</p>
      <p className="text-surface-500 dark:text-navy-400 font-data">
        Avg risk: <strong>{payload[0].value}</strong>/100
      </p>
      <p className="text-surface-500 dark:text-navy-400">
        {payload[0].payload.total} tender{payload[0].payload.total !== 1 ? "s" : ""}
      </p>
    </div>
  );
};

export default function DepartmentRiskChart({ tenders }: Props) {
  const data = buildData(tenders);
  return (
    <motion.div
      variants={fadeUp}
      initial="hidden"
      animate="visible"
      className="card-elevated h-64"
    >
      <h3 className="text-[11px] font-bold text-surface-400 dark:text-navy-400
                     uppercase tracking-widest mb-4">
        Avg Risk Score by Department
      </h3>
      {data.length === 0 ? (
        <div className="flex items-center justify-center h-40 text-sm
                        text-surface-400 dark:text-navy-500">
          No department data available
        </div>
      ) : (
        <ResponsiveContainer width="100%" height="82%">
          <BarChart data={data} layout="vertical" margin={{ top: 0, right: 36, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,.15)" horizontal={false} />
            <XAxis
              type="number" domain={[0, 100]}
              tick={{ fontSize: 10, fill: "#94A3B8", fontFamily: "JetBrains Mono" }}
              axisLine={false} tickLine={false}
            />
            <YAxis
              type="category" dataKey="dept" width={160}
              tick={{ fontSize: 10, fill: "#64748B", fontFamily: "Manrope" }}
              axisLine={false} tickLine={false}
            />
            <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(99,102,241,.06)" }} />
            <Bar dataKey="avgScore" radius={[0, 5, 5, 0]} maxBarSize={18}
              label={{ position: "right", fontSize: 10, fill: "#94A3B8",
                       fontFamily: "JetBrains Mono",
                       formatter: (v: number) => v > 0 ? v : "" }}>
              {data.map(entry => (
                <Cell key={entry.dept} fill={barFill(entry.avgScore)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </motion.div>
  );
}
