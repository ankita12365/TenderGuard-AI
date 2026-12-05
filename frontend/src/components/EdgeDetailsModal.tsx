/**
 * EdgeDetailsModal — Interactive edge evidence display for collusion network
 * 
 * Shows relationship details when user clicks an edge:
 * - Relationship type and strength
 * - Supporting data (co-bidding history, shared entities)
 * - Detection algorithms and metrics
 * - Investigative signals and recommendations
 */

import { X, Users, Building2, Landmark, TrendingUp, AlertTriangle, Network } from "lucide-react";
import type { CollusionLink, CollusionNode } from "@/types";

interface EdgeDetailsModalProps {
  link: CollusionLink;
  sourceNode: CollusionNode;
  targetNode: CollusionNode;
  onClose: () => void;
}

export default function EdgeDetailsModal({ link, sourceNode, targetNode, onClose }: EdgeDetailsModalProps) {
  const relationshipTypes: string[] = [];
  if (link.shared_director) relationshipTypes.push("Shared Director");
  if (link.shared_address) relationshipTypes.push("Shared Address");
  if (link.shared_bank) relationshipTypes.push("Shared Bank Account");
  if (link.co_bid_count > 0) relationshipTypes.push("Co-Bidding History");

  const jaccardSimilarity = (link.jaccard_similarity ?? 0).toFixed(3);
  const evidenceSource = link.evidence_source === "observed" ? "Observed (Registry / Corporate Tie)" : "Inferred (Co-Bidding Projection)";
  const relType = (link.relationship_type || "co_bidding_projection").replace(/_/g, " ");
  const confidencePct = Math.round((link.confidence ?? 0.5) * 100);
  
  // Relationship strength category
  const getStrengthCategory = () => {
    if (link.weight >= 7) return { label: "Very Strong", color: "text-red-500", bg: "bg-red-500/10", border: "border-red-500/30" };
    if (link.weight >= 5) return { label: "Strong", color: "text-orange-500", bg: "bg-orange-500/10", border: "border-orange-500/30" };
    if (link.weight >= 3) return { label: "Moderate", color: "text-amber-500", bg: "bg-amber-500/10", border: "border-amber-500/30" };
    return { label: "Weak", color: "text-blue-500", bg: "bg-blue-500/10", border: "border-blue-500/30" };
  };

  const strength = getStrengthCategory();

  // Temporal drift interpretation
  const driftInterpretation = () => {
    if (link.temporal_drift_score >= 45) {
      return {
        label: "Emerging Cartel Risk",
        description: "Sudden increase in coordinated bidding activity. High temporal drift indicates newly formed or reactivated collusion.",
        color: "text-pink-500",
        icon: <TrendingUp size={16} />,
      };
    }
    if (link.temporal_drift_score >= 25) {
      return {
        label: "Moderate Activity Change",
        description: "Notable shift in bidding patterns. Worth monitoring for emerging coordination.",
        color: "text-amber-500",
        icon: <TrendingUp size={16} />,
      };
    }
    return {
      label: "Stable Pattern",
      description: "Consistent historical relationship without recent activity spikes.",
      color: "text-blue-500",
      icon: <Network size={16} />,
    };
  };

  const drift = driftInterpretation();

  // Detection algorithms used
  const algorithms = [
    {
      name: "Bipartite Graph Projection",
      description: "Connects vendors who bid on same tenders. Projects vendor-tender bipartite graph into vendor-vendor network.",
      application: "Identifies coordinated market participation patterns",
    },
    {
      name: "Jaccard Similarity",
      description: `Measures bidding overlap. J(A,B) = |A ∩ B| / |A ∪ B|. Score: ${jaccardSimilarity}`,
      application: "Quantifies how often these vendors bid together vs independently",
    },
    {
      name: "Temporal Graph Analysis",
      description: `Applies exponential decay to recent activity. Drift score: ${link.temporal_drift_score.toFixed(1)}`,
      application: "Detects sudden changes in coordination patterns over time",
    },
    {
      name: "Graph Centrality & Provenance",
      description: `Degree Centrality: Source=${sourceNode.degree_centrality ?? sourceNode.degree}, Target=${targetNode.degree_centrality ?? targetNode.degree}. Source: ${evidenceSource} (${relType}, confidence ${confidencePct}%${link.observation_date ? `, observed ${link.observation_date}` : ""}).`,
      application: "Distinguishes observed registry evidence from inferred co-bidding links",
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4" onClick={onClose}>
      <div
        className="bg-white dark:bg-navy-900 rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto border border-surface-200 dark:border-navy-700"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="sticky top-0 bg-white dark:bg-navy-900 border-b border-surface-200 dark:border-navy-700 p-5 flex items-start justify-between z-10">
          <div>
            <h2 className="text-lg font-bold text-surface-900 dark:text-white flex items-center gap-2">
              <Network size={20} className="text-indigo-500" />
              Vendor Relationship Evidence
            </h2>
            <p className="text-sm text-surface-500 dark:text-navy-400 mt-1">
              {sourceNode.name} ↔ {targetNode.name}
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-surface-100 dark:hover:bg-navy-800 transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 space-y-6">
          {/* Relationship Strength */}
          <div>
            <h3 className="text-sm font-bold text-surface-700 dark:text-navy-300 mb-3 uppercase tracking-wide">
              Relationship Strength
            </h3>
            <div className={`p-4 rounded-xl border-2 ${strength.bg} ${strength.border}`}>
              <div className="flex items-center justify-between mb-3">
                <span className={`text-lg font-bold ${strength.color}`}>{strength.label}</span>
                <span className="text-sm font-mono text-surface-600 dark:text-navy-400">
                  Weight: {link.weight.toFixed(1)} | Co-bids: {link.co_bid_count}
                </span>
              </div>
              <div className="h-2 bg-surface-200 dark:bg-navy-800 rounded-full overflow-hidden">
                <div
                  className={`h-full ${strength.color.replace('text-', 'bg-')}`}
                  style={{ width: `${Math.min(100, link.weight * 10)}%` }}
                />
              </div>
            </div>
          </div>

          {/* Temporal Drift Analysis */}
          <div>
            <h3 className="text-sm font-bold text-surface-700 dark:text-navy-300 mb-3 uppercase tracking-wide">
              Temporal Activity Pattern
            </h3>
            <div className="p-4 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700 space-y-2">
              <div className="flex items-center gap-2">
                <span className={drift.color}>{drift.icon}</span>
                <span className="font-bold text-surface-900 dark:text-white">{drift.label}</span>
              </div>
              <p className="text-sm text-surface-600 dark:text-navy-400">{drift.description}</p>
              <div className="mt-2 text-xs font-mono text-surface-500 dark:text-navy-500">
                Drift Score: {link.temporal_drift_score.toFixed(2)}/100
              </div>
            </div>
          </div>

          {/* Supporting Evidence */}
          <div>
            <h3 className="text-sm font-bold text-surface-700 dark:text-navy-300 mb-3 uppercase tracking-wide">
              Supporting Evidence
            </h3>
            <div className="space-y-2">
              {link.co_bid_count > 0 && (
                <div className="flex items-start gap-3 p-3 rounded-lg bg-indigo-50 dark:bg-indigo-950/20 border border-indigo-200/60 dark:border-indigo-900/40">
                  <Users size={16} className="text-indigo-500 mt-0.5 flex-shrink-0" />
                  <div className="text-sm">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Co-Bidding History: {link.co_bid_count} shared tenders
                    </p>
                    <p className="text-surface-600 dark:text-navy-400 text-xs mt-1">
                      These vendors submitted bids on {link.co_bid_count} of the same procurement opportunities, indicating coordinated market participation.
                    </p>
                  </div>
                </div>
              )}

              {link.shared_director && (
                <div className="flex items-start gap-3 p-3 rounded-lg bg-orange-50 dark:bg-orange-950/20 border border-orange-200/60 dark:border-orange-900/40">
                  <Users size={16} className="text-orange-500 mt-0.5 flex-shrink-0" />
                  <div className="text-sm">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Shared Company Director
                    </p>
                    <p className="text-surface-600 dark:text-navy-400 text-xs mt-1">
                      Both vendors share at least one common director or beneficial owner. This may indicate shell company structure designed to circumvent competition rules.
                    </p>
                  </div>
                </div>
              )}

              {link.shared_address && (
                <div className="flex items-start gap-3 p-3 rounded-lg bg-amber-50 dark:bg-amber-950/20 border border-amber-200/60 dark:border-amber-900/40">
                  <Building2 size={16} className="text-amber-500 mt-0.5 flex-shrink-0" />
                  <div className="text-sm">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Shared Business Address
                    </p>
                    <p className="text-surface-600 dark:text-navy-400 text-xs mt-1">
                      Both vendors are registered at the same physical address. Common in shell company networks created to simulate competition.
                    </p>
                  </div>
                </div>
              )}

              {link.shared_bank && (
                <div className="flex items-start gap-3 p-3 rounded-lg bg-red-50 dark:bg-red-950/20 border border-red-200/60 dark:border-red-900/40">
                  <Landmark size={16} className="text-red-500 mt-0.5 flex-shrink-0" />
                  <div className="text-sm">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Shared Bank Account
                    </p>
                    <p className="text-surface-600 dark:text-navy-400 text-xs mt-1">
                      Payment records indicate both vendors use the same bank account. Strong indicator of common beneficial ownership despite separate legal entities.
                    </p>
                  </div>
                </div>
              )}

              {relationshipTypes.length === 0 && (
                <div className="p-3 rounded-lg bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700 text-sm text-surface-600 dark:text-navy-400">
                  No formal relationship indicators detected. Connection based solely on co-bidding pattern analysis.
                </div>
              )}
            </div>
          </div>

          {/* Detection Algorithms */}
          <div>
            <h3 className="text-sm font-bold text-surface-700 dark:text-navy-300 mb-3 uppercase tracking-wide">
              Detection Algorithms
            </h3>
            <div className="space-y-3">
              {algorithms.map((algo, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-lg bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700"
                >
                  <p className="text-sm font-bold text-surface-900 dark:text-white mb-1">{algo.name}</p>
                  <p className="text-xs text-surface-600 dark:text-navy-400 mb-2">{algo.description}</p>
                  <p className="text-[11px] text-indigo-600 dark:text-indigo-400 font-semibold">
                    → {algo.application}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Investigative Recommendation */}
          <div className="p-4 bg-amber-50 dark:bg-amber-950/20 border-2 border-amber-500/30 rounded-xl">
            <div className="flex items-start gap-3">
              <AlertTriangle size={18} className="text-amber-500 mt-0.5 flex-shrink-0" />
              <div>
                <h4 className="text-sm font-bold text-surface-900 dark:text-white mb-2">
                  Investigative Recommendation
                </h4>
                <ul className="text-sm text-surface-700 dark:text-navy-300 space-y-1 list-disc list-inside">
                  <li>Cross-reference company registration documents and beneficial ownership records</li>
                  <li>Interview procurement officers about vendor selection rationale</li>
                  <li>Analyze historical bid prices for evidence of price coordination</li>
                  <li>Review technical proposal quality to identify cover bidding</li>
                  <li>Monitor future bidding activity for continued coordination patterns</li>
                </ul>
                <p className="text-xs text-surface-600 dark:text-navy-400 mt-3 italic">
                  <strong>Note:</strong> This relationship represents an investigative signal based on graph analysis and pattern matching, 
                  not conclusive evidence of collusion. Human investigation and legal review required.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
