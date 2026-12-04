/**
 * "Similar Past Cases" side panel — shown on Tender Detail.
 * Fetches up to 3 assessed tenders in the same category with the
 * closest risk score using GET /analytics/similar-cases/{tender_id}.
 */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { GitCompare } from "lucide-react";
import { fetchSimilarCases } from "@/services/api";
import type { SimilarCase, RiskCategory } from "@/types";
import RiskBadge from "./RiskBadge";
import { fadeUp } from "@/lib/motion";

interface Props { tenderId: number }

export default function SimilarCases({ tenderId }: Props) {
  const [cases,   setCases]   = useState<SimilarCase[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchSimilarCases(tenderId, 3)
      .then(setCases)
      .catch(() => setCases([]))
      .finally(() => setLoading(false));
  }, [tenderId]);

  if (loading) return (
    <div className="card-elevated space-y-3">
      {[1,2,3].map(i => <div key={i} className="h-12 skeleton rounded-lg" />)}
    </div>
  );
  if (cases.length === 0) return null;

  return (
    <div className="card-elevated space-y-3">
      <div className="flex items-center gap-2">
        <GitCompare size={14} className="text-indigo-500" />
        <h3 className="text-xs font-bold text-surface-500 dark:text-navy-400 uppercase tracking-widest">
          Similar Past Cases
        </h3>
      </div>

      {cases.map((c, i) => (
        <motion.div
          key={c.tender_id}
          custom={i}
          variants={fadeUp}
          initial="hidden"
          animate="visible"
          className="rounded-xl border border-surface-100 dark:border-navy-700 p-3 hover:border-indigo-200 dark:hover:border-indigo-700 transition-colors"
        >
          <div className="flex items-start gap-2 mb-1.5">
            <Link
              to={`/tenders/${c.tender_id}`}
              className="flex-1 text-xs font-semibold text-indigo-600 hover:text-indigo-500 line-clamp-2 leading-snug"
            >
              {c.title}
            </Link>
            <RiskBadge level={c.risk_category as RiskCategory} score={c.risk_score} size="sm" animate={false} />
          </div>
          {c.department && (
            <p className="text-[10px] text-surface-400 dark:text-navy-500 mb-1">{c.department}</p>
          )}
          {c.summary_sentence && (
            <p className="text-[11px] text-surface-500 dark:text-navy-400 line-clamp-2 leading-relaxed">
              {c.summary_sentence}
            </p>
          )}
          <p className="text-[10px] text-surface-300 dark:text-navy-600 mt-1 font-data">
            Δ score: {(c.diff * 100).toFixed(1)} pts
          </p>
        </motion.div>
      ))}
    </div>
  );
}
