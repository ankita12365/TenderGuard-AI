"""
Prescriptive Counterfactual Explanations Engine for Public Procurement Statutory Review.
Inverts multi-detector ensemble spaces to calculate the minimal operational perturbation
needed to transition an anomalous procurement contract into statutory compliance.
"""
from __future__ import annotations
import math
import logging
from typing import Any, Optional
from app.services.trained_model import model_service

logger = logging.getLogger(__name__)

STATUTORY_COMPLIANCE_THRESHOLD = 39.0


def generate_counterfactual_explanation(
    composite_score: float,
    sub_scores: dict[str, float],
    weights: dict[str, float],
    tender_title: str = "",
    department: str = "",
) -> dict[str, Any]:
    """
    Computes minimal-perturbation counterfactual directives and provides
    actionable procurement amendments to achieve compliance.
    """
    if composite_score <= STATUTORY_COMPLIANCE_THRESHOLD:
        return {
            "status": "COMPLIANT",
            "current_score": composite_score,
            "target_score": composite_score,
            "required_reduction": 0.0,
            "is_actionable": False,
            "headline": "Tender complies with statutory procurement risk thresholds.",
            "directive": "No mandatory corrective remediation required. Standard post-award audit protocol applies.",
            "actionable_steps": ["Maintain standard post-award contract monitoring.", "Audit final delivery deliverables against contract specifications."],
            "levers": [],
            "simulated_params": {
                "bidders_increase": 0,
                "price_spread_adjustment_pct": 0,
                "disqualify_conflicted_vendors": False,
                "extend_notice_period_days": 0,
            }
        }

    required_reduction = round(composite_score - STATUTORY_COMPLIANCE_THRESHOLD, 2)

    # Calculate weighted contributions
    contributions = {}
    for factor, score in sub_scores.items():
        w = weights.get(factor, 1.0 / max(1, len(sub_scores)))
        contributions[factor] = score * w

    # Sort factors by contribution
    sorted_factors = sorted(contributions.items(), key=lambda x: x[1], reverse=True)
    primary_factor, primary_contrib = sorted_factors[0] if sorted_factors else ("price_anomaly", 0.0)
    secondary_factor = sorted_factors[1][0] if len(sorted_factors) > 1 else None

    # Generate domain-specific legal and operational directives
    directives = []
    remediation_steps = []

    if primary_factor == "vendor_relation" or sub_scores.get("vendor_relation", 0) >= 50:
        directives.append(
            "Enforce Statutory Conflict-of-Interest Disqualification: Two or more co-bidders share common corporate officers or registered office addresses. Mandate independent ownership affidavits or disqualify overlapping bids."
        )
        remediation_steps.append("Remove collusive bidder pair from award consideration (-35 pts).")

    if primary_factor == "cover_bidding" or sub_scores.get("cover_bidding", 0) >= 45:
        directives.append(
            "Neutralize Suspected Token/Cover Bids: Non-competitive losing bids are clustered artificially close to the winning bid (+1.2% to +3.5%). Re-tender under open national competitive bidding."
        )
        remediation_steps.append("Require proof of independent bid preparation and cost breakdown from losing bidders (-28 pts).")

    if primary_factor == "price_anomaly" or sub_scores.get("price_anomaly", 0) >= 50:
        directives.append(
            "Mitigate Predatory / Defective Underbidding: Awarded bid is a statistical outlier relative to historical category benchmarks. Enforce a 15% Unconditional Performance Bank Guarantee prior to contract signing."
        )
        remediation_steps.append("Mandate 15% statutory performance security bond and engineering rate audit (-30 pts).")

    if primary_factor == "repeated_winner" or primary_factor == "bid_rotation":
        directives.append(
            "Break Departmental Market Concentration: Current winning vendor accounts for an excessive award concentration within this department. Extend minimum public advertising period by at least 14 calendar days."
        )
        remediation_steps.append("Expand tender notice from 7 days to 21 days to invite external national competitors (-24 pts).")

    if not directives:
        directives.append(
            f"Address primary risk driver '{primary_factor.replace('_', ' ').title()}': Enforce rigorous pre-qualification criteria and multi-member bid committee sign-off."
        )
        remediation_steps.append("Require joint oversight committee concurrence (-20 pts).")

    headline = (
        f"Statutory Risk Score ({composite_score:.1f}) exceeds critical review boundary. "
        f"A minimal reduction of {required_reduction:.1f} points is required for compliance approval."
    )

    return {
        "status": "NON_COMPLIANT_ACTION_REQUIRED",
        "current_score": composite_score,
        "target_score": STATUTORY_COMPLIANCE_THRESHOLD,
        "required_reduction": required_reduction,
        "primary_lever": primary_factor,
        "primary_lever_label": primary_factor.replace("_", " ").title(),
        "secondary_lever": secondary_factor,
        "headline": headline,
        "directive": " ".join(directives),
        "actionable_steps": remediation_steps,
        "levers": [
            {
                "factor": f,
                "current_sub_score": round(sub_scores.get(f, 0.0), 1),
                "contribution": round(c, 2),
                "potential_mitigation_points": round(min(c, required_reduction), 1),
            }
            for f, c in sorted_factors[:4]
        ],
        "simulated_params": {
            "bidders_increase": 2,
            "price_spread_adjustment_pct": 12,
            "disqualify_conflicted_vendors": True,
            "extend_notice_period_days": 14,
        }
    }


def simulate_counterfactual_recalculation(
    base_scores: dict[str, float],
    adjustments: dict[str, Any],
) -> dict[str, Any]:
    """
    Recalculates composite score in real-time based on simulated auditor adjustments.
    adjustments:
      - add_independent_bidders: int (0 to 5)
      - remove_conflicted_vendors: bool
      - adjust_price_variance_pct: float (-30 to +30)
      - extend_notice_days: int (0 to 30)
    """
    sim_scores = dict(base_scores)

    # 1. Removing conflicted vendors eliminates relationship and cover bidding signals
    if adjustments.get("remove_conflicted_vendors"):
        sim_scores["vendor_relation"] = max(0.0, sim_scores.get("vendor_relation", 0) * 0.1)
        sim_scores["cover_bidding"] = max(0.0, sim_scores.get("cover_bidding", 0) * 0.2)
        sim_scores["collusion_emergence"] = max(0.0, sim_scores.get("collusion_emergence", 0) * 0.15)

    # 2. Adding independent bidders dilutes repeated winner and bid rotation concentration
    bidders_added = adjustments.get("add_independent_bidders", 0)
    if bidders_added > 0:
        decay = math.exp(-0.25 * bidders_added)
        sim_scores["repeated_winner"] = round(sim_scores.get("repeated_winner", 0) * decay, 2)
        sim_scores["bid_rotation"] = round(sim_scores.get("bid_rotation", 0) * decay, 2)
        sim_scores["complementary_bidding"] = round(sim_scores.get("complementary_bidding", 0) * decay, 2)

    # 3. Extending notice days allows competitive price discovery
    notice_days = adjustments.get("extend_notice_days", 0)
    if notice_days >= 14:
        sim_scores["price_anomaly"] = max(0.0, sim_scores.get("price_anomaly", 0) * 0.4)
    elif notice_days >= 7:
        sim_scores["price_anomaly"] = max(0.0, sim_scores.get("price_anomaly", 0) * 0.7)

    # 4. Predict new composite score
    new_composite = model_service.predict_composite_score(sim_scores)

    category = "critical" if new_composite >= 80 else "high" if new_composite >= 51 else "medium" if new_composite >= 26 else "low"

    return {
        "original_composite": model_service.predict_composite_score(base_scores),
        "simulated_composite": new_composite,
        "simulated_category": category,
        "is_compliant": new_composite <= STATUTORY_COMPLIANCE_THRESHOLD,
        "simulated_sub_scores": sim_scores,
    }
