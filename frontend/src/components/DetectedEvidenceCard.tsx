/**
 * DetectedEvidenceCard — Evidence-based fraud detection display
 * 
 * Shows concrete evidence for each detected anomaly with:
 * - Supporting records and data
 * - Detection algorithm description
 * - Links to original evidence
 * - Recommended investigative actions
 */

import { AlertTriangle, Users, TrendingUp, Network, RotateCcw, Shield, Building2 } from "lucide-react";
import type { ExplanationResult, RiskAssessment } from "@/types";

interface DetectedEvidenceProps {
  explain: ExplanationResult | null;
  ra: RiskAssessment | null;
  tenderId: number;
  onNavigateVendor?: (vendorId: number) => void;
}

interface EvidenceItem {
  icon: React.ReactNode;
  title: string;
  severity: "critical" | "high" | "medium" | "low";
  score: number;
  evidence: string[];
  algorithm: string;
  recommendation: string;
  linkText?: string;
  linkAction?: () => void;
}

export default function DetectedEvidenceCard({ explain, ra, tenderId, onNavigateVendor }: DetectedEvidenceProps) {
  if (!explain || !ra) return null;

  // Extract detector scores from explanation
  const subScores = (ra.explanation_json as any)?.sub_scores || {};
  const detectorDetails = (ra.explanation_json as any)?.detail || {};
  
  const evidenceItems: EvidenceItem[] = [];

  // Price Anomaly Evidence
  if (subScores.price_anomaly >= 15) {
    const priceDetail = detectorDetails.price_anomaly || {};
    evidenceItems.push({
      icon: <TrendingUp size={16} />,
      title: "Unusual Pricing Pattern",
      severity: subScores.price_anomaly >= 50 ? "critical" : subScores.price_anomaly >= 30 ? "high" : "medium",
      score: subScores.price_anomaly,
      evidence: [
        priceDetail.reason || "Statistical price anomaly detected",
        priceDetail.zscore ? `Z-score: ${priceDetail.zscore.toFixed(2)} standard deviations from category mean` : "",
        priceDetail.isolation_score ? `Isolation Forest anomaly score: ${priceDetail.isolation_score.toFixed(3)}` : "",
      ].filter(Boolean),
      algorithm: "Uses Isolation Forest (scikit-learn) per category with z-score fallback for small samples. Flags bids that deviate significantly from historical pricing patterns.",
      recommendation: "Compare bid amounts with historical category averages. Review vendor cost breakdown justification.",
    });
  }

  // Repeated Winner Evidence
  if (subScores.repeated_winner >= 15) {
    const winnerDetail = detectorDetails.repeated_winner || {};
    const winCount = winnerDetail.win_count || 0;
    const totalTenders = winnerDetail.total_tenders || 0;
    const winRate = totalTenders > 0 ? ((winCount / totalTenders) * 100).toFixed(1) : "N/A";
    
    evidenceItems.push({
      icon: <RotateCcw size={16} />,
      title: "Repeated Winner Pattern",
      severity: subScores.repeated_winner >= 50 ? "critical" : subScores.repeated_winner >= 30 ? "high" : "medium",
      score: subScores.repeated_winner,
      evidence: [
        `Won ${winCount} of ${totalTenders} recent tenders in this department (${winRate}% win rate)`,
        winnerDetail.department ? `Department: ${winnerDetail.department}` : "",
        "Concentration exceeds statistical threshold for competitive procurement",
      ].filter(Boolean),
      algorithm: "Tracks historical win concentration per department over configurable sliding window. Flags vendors with disproportionate award frequency.",
      recommendation: "Investigate procurement officer relationships. Review if specifications favor specific vendor capabilities.",
    });
  }

  // Vendor Relationship Evidence
  if (subScores.vendor_relation >= 15) {
    const relDetail = detectorDetails.vendor_relation || {};
    const tieCount = relDetail.flagged_ties_count || relDetail.total_pairs || 0;
    
    evidenceItems.push({
      icon: <Network size={16} />,
      title: "Suspicious Vendor Relationships",
      severity: subScores.vendor_relation >= 50 ? "critical" : subScores.vendor_relation >= 30 ? "high" : "medium",
      score: subScores.vendor_relation,
      evidence: [
        `${tieCount} competing ${tieCount === 1 ? 'vendor pair shares' : 'vendor pairs share'} corporate ties`,
        relDetail.shared_directors ? "Shared company directors detected" : "",
        relDetail.shared_addresses ? "Registered at same business address" : "",
        relDetail.co_bidding_pattern ? "History of coordinated bidding on same tenders" : "",
      ].filter(Boolean),
      algorithm: "Analyzes vendor_relationships table for shared directors, addresses, bank accounts, and co-bidding history.",
      recommendation: "Cross-reference company registration records and beneficial ownership disclosures.",
      linkText: "View Collusion Network →",
      linkAction: () => window.location.href = `/collusion?tender=${tenderId}`,
    });
  }

  // Collusion Emergence Evidence
  if (subScores.collusion_emergence >= 15) {
    const emgDetail = detectorDetails.collusion_emergence || {};
    evidenceItems.push({
      icon: <Network size={16} />,
      title: "Accelerating Co-Bidding Frequency",
      severity: subScores.collusion_emergence >= 50 ? "critical" : subScores.collusion_emergence >= 30 ? "high" : "medium",
      score: subScores.collusion_emergence,
      evidence: [
        `Temporal acceleration detected across ${emgDetail.pairs_evaluated || 1} bidder pair(s).`,
        "Recent co-bidding intervals are shorter than historical baseline.",
      ],
      algorithm: "Measures temporal acceleration in pairwise co-bidding timestamps prior to the tender date.",
      recommendation: "Review recent joint participation history in Collusion Network.",
    });
  }

  // Bid Rotation Evidence
  if (subScores.bid_rotation >= 15) {
    evidenceItems.push({
      icon: <RotateCcw size={16} />,
      title: "Potential Bid Rotation",
      severity: subScores.bid_rotation >= 50 ? "critical" : subScores.bid_rotation >= 30 ? "high" : "medium",
      score: subScores.bid_rotation,
      evidence: [
        "Rotating winner pattern among same vendor group detected",
        "Vendors take turns winning contracts over time",
        "Cover bidding by cartel members maintains appearance of competition",
      ],
      algorithm: "Detects when vendors in relationship network alternate wins chronologically. Identifies cartels using rotation strategy to divide market.",
      recommendation: "Analyze historical award sequences. Interview procurement officers about vendor selection rationale.",
    });
  }

  // Cover Bidding Evidence
  if (subScores.cover_bidding >= 15) {
    evidenceItems.push({
      icon: <Shield size={16} />,
      title: "Cover Bidding Indicators",
      severity: subScores.cover_bidding >= 50 ? "critical" : subScores.cover_bidding >= 30 ? "high" : "medium",
      score: subScores.cover_bidding,
      evidence: [
        "Non-competitive bids submitted to create false competition",
        "Losing bids suspiciously close to or above winning bid",
        "Pattern suggests coordinated bid submission",
      ],
      algorithm: "Analyzes bid clustering patterns. Flags tenders where losing bids appear designed to lose (deliberately high prices or incomplete specifications).",
      recommendation: "Review bid evaluation criteria. Examine technical proposal quality of losing bidders.",
    });
  }

  // Complementary Bidding Evidence
  if (subScores.complementary_bidding >= 15) {
    evidenceItems.push({
      icon: <Building2 size={16} />,
      title: "Complementary Bidding Pattern",
      severity: subScores.complementary_bidding >= 50 ? "critical" : subScores.complementary_bidding >= 30 ? "high" : "medium",
      score: subScores.complementary_bidding,
      evidence: [
        "Vendors specialize in different tender types within cartel",
        "Coordinated non-competition in each other's territories",
        "Market division strategy detected",
      ],
      algorithm: "Detects when related vendors consistently bid on non-overlapping tender categories or regions, suggesting market allocation agreement.",
      recommendation: "Map vendor participation across categories and departments. Identify suspicious gaps in competitive bidding.",
    });
  }

  if (evidenceItems.length === 0) {
    return (
      <div className="card-elevated backdrop-blur-md p-6">
        <div className="flex items-center gap-3 text-emerald-600 dark:text-emerald-400">
          <Shield size={20} />
          <div>
            <h3 className="font-bold">No Significant Anomalies Detected</h3>
            <p className="text-sm text-surface-600 dark:text-navy-400 mt-1">
              This tender passed all fraud detection checks within acceptable thresholds.
            </p>
          </div>
        </div>
      </div>
    );
  }

  const severityColor = (severity: string) => {
    switch (severity) {
      case "critical": return "border-red-500/30 bg-red-500/5";
      case "high": return "border-orange-500/30 bg-orange-500/5";
      case "medium": return "border-amber-500/30 bg-amber-500/5";
      default: return "border-blue-500/30 bg-blue-500/5";
    }
  };

  const severityIconColor = (severity: string) => {
    switch (severity) {
      case "critical": return "text-red-500";
      case "high": return "text-orange-500";
      case "medium": return "text-amber-500";
      default: return "text-blue-500";
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-start gap-3 p-4 bg-amber-500/10 border border-amber-500/30 rounded-xl">
        <AlertTriangle size={20} className="text-amber-500 mt-0.5 flex-shrink-0" />
        <div className="text-sm">
          <p className="font-bold text-surface-900 dark:text-white">
            Recommended Action
          </p>
          <p className="text-surface-700 dark:text-navy-300 mt-1">
            Investigate vendor ownership, review procurement records, and cross-reference with historical patterns. 
            <span className="font-semibold"> A high risk score does not prove fraud</span> — it indicates anomalies requiring human investigation.
          </p>
        </div>
      </div>

      <div className="space-y-3">
        {evidenceItems.map((item, idx) => (
          <div
            key={idx}
            className={`card-elevated border-2 ${severityColor(item.severity)} space-y-3`}
          >
            {/* Header */}
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <div className={`p-2 rounded-lg bg-surface-100 dark:bg-navy-800 ${severityIconColor(item.severity)}`}>
                  {item.icon}
                </div>
                <div>
                  <h4 className="font-bold text-surface-900 dark:text-white">{item.title}</h4>
                  <p className="text-xs text-surface-500 dark:text-navy-400 mt-0.5">
                    Detection Score: {item.score.toFixed(1)}/100
                  </p>
                </div>
              </div>
              <span className={`px-2 py-1 rounded-full text-[10px] font-bold uppercase ${
                item.severity === "critical" ? "bg-red-500/20 text-red-600 dark:text-red-400" :
                item.severity === "high" ? "bg-orange-500/20 text-orange-600 dark:text-orange-400" :
                item.severity === "medium" ? "bg-amber-500/20 text-amber-600 dark:text-amber-400" :
                "bg-blue-500/20 text-blue-600 dark:text-blue-400"
              }`}>
                {item.severity}
              </span>
            </div>

            {/* Evidence Points */}
            <div className="space-y-2">
              <p className="text-xs font-bold text-surface-700 dark:text-navy-300 uppercase tracking-wide">
                Detected Evidence
              </p>
              {item.evidence.map((evidence, i) => (
                <div key={i} className="flex items-start gap-2 text-sm">
                  <span className="text-indigo-500 mt-1">•</span>
                  <span className="text-surface-800 dark:text-navy-200">{evidence}</span>
                </div>
              ))}
            </div>

            {/* Algorithm */}
            <div className="pt-3 border-t border-surface-200 dark:border-navy-700">
              <p className="text-xs font-bold text-surface-700 dark:text-navy-300 mb-1">Detection Algorithm</p>
              <p className="text-xs text-surface-600 dark:text-navy-400">{item.algorithm}</p>
            </div>

            {/* Recommendation */}
            <div className="pt-3 border-t border-surface-200 dark:border-navy-700">
              <p className="text-xs font-bold text-surface-700 dark:text-navy-300 mb-1">Investigative Action</p>
              <p className="text-xs text-surface-600 dark:text-navy-400">{item.recommendation}</p>
            </div>

            {/* Link to Evidence */}
            {item.linkText && item.linkAction && (
              <div className="pt-2">
                <button
                  onClick={item.linkAction}
                  className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:text-indigo-700 dark:hover:text-indigo-300 transition-colors"
                >
                  {item.linkText}
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Disclaimer */}
      <div className="text-[11px] text-surface-500 dark:text-navy-500 italic p-3 bg-surface-50 dark:bg-navy-900/30 rounded-lg border border-surface-200 dark:border-navy-800">
        <strong>Illustrative scenario only.</strong> Every detected anomaly represents an investigative signal based on statistical analysis and pattern matching. 
        Supporting records, calculations, and algorithm descriptions are provided for auditor verification. 
        High risk scores indicate procurement patterns requiring human investigation, not conclusive evidence of fraud or criminal activity.
      </div>
    </div>
  );
}
