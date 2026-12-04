import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from "recharts";
import { motion } from "framer-motion";
import { fadeUp } from "@/lib/motion";

interface DataPoint { level: string; count: number }
interface Props { data: DataPoint[] }

const COLORS: Record<string, string> = {
  Low:      "#10B981",
  Medium:   "#F59E0B",
  High:     "#F97316",
  Critical: "#EF4444",
};

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-white dark:bg-navy-800 border border-surface-200 dark:border-navy-700
                    rounded-xl shadow-card-md px-3 py-2 text-sm">
      <p className="font-bold text-surface-700 dark:text-navy-200">{label} Risk</p>
      <p className="text-surface-500 dark:text-navy-400 font-data">
        {payload[0].value} tender{payload[0].value !== 1 ? "s" : ""}
      </p>
    </div>
  );
};

export default function RiskDistributionChart({ data }: Props) {
  const hasData = data.some(d => d.count > 0);
  return (
    <motion.div
      variants={fadeUp}
      initial="hidden"
      animate="visible"
      className="card-elevated h-64"
    >
      <h3 className="text-[11px] font-bold text-surface-400 dark:text-navy-400
                     uppercase tracking-widest mb-4">
        Tenders by Risk Category
      </h3>
      {!hasData ? (
        <div className="flex items-center justify-center h-40 text-sm
                        text-surface-400 dark:text-navy-500">
          No scored tenders yet
        </div>
      ) : (
        <ResponsiveContainer width="100%" height="82%">
          <BarChart data={data} margin={{ top: 0, right: 8, left: -24, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,.15)" vertical={false} />
            <XAxis
              dataKey="level"
              tick={{ fontSize: 11, fill: "#94A3B8", fontFamily: "Manrope" }}
              axisLine={false} tickLine={false}
            />
            <YAxis
              tick={{ fontSize: 11, fill: "#94A3B8", fontFamily: "JetBrains Mono" }}
              axisLine={false} tickLine={false} allowDecimals={false}
            />
            <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(99,102,241,.06)" }} />
            <Bar dataKey="count" radius={[6, 6, 0, 0]} maxBarSize={56}>
              {data.map(entry => (
                <Cell key={entry.level} fill={COLORS[entry.level] ?? "#94A3B8"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </motion.div>
  );
}
