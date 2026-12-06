"""
Centralised Risk Policy, Thresholds, Detector Requirements & Alert Rules — TenderGuard AI.

Single source of truth for:
  - Risk category cutoffs & insufficient-data handling
  - Minimum data completeness & per-detector input requirements
  - Available-only weighted scoring normalization
  - Non-suppressive hybrid risk combination (ML + statistical + graph)
  - Independent evidence-based investigation alerts
"""
from __future__ import annotations

from typing import Any, Optional

RISK_CUTOFFS: dict[str, float] = {
    "critical": 76.0,
    "high": 51.0,
    "medium": 26.0,
    "low": 0.0,
}

FLAG_THRESHOLD: float = 50.0
MIN_BIDS_FOR_SCORING: int = 2
MIN_COMPLETENESS_PCT: float = 40.0

DETECTOR_REQUIREMENTS: dict[str, dict[str, Any]] = {
    "price_anomaly": {
        "min_tender_bids": 1,
        "min_category_history_if": 6,
        "min_category_history_z": 2,
        "description": "Requires >= 1 tender bid and >= 2 historical winning bids in the same category.",
    },
    "repeated_winner": {
        "requires_winner": True,
        "min_win_history": 1,
        "description": "Requires an identified winning vendor and >= 1 prior awarded tender in the department.",
    },
    "vendor_relation": {
        "min_tender_bids": 2,
        "description": "Requires >= 2 bidders on the tender to evaluate inter-vendor relationships.",
    },
    "bid_rotation": {
        "requires_winner": True,
        "min_win_history": 4,
        "description": "Requires an identified winner and >= 4 prior awarded tenders in the department.",
    },
    "cover_bidding": {
        "min_tender_bids": 2,
        "description": "Requires >= 2 bids on the tender to evaluate bid spacing and cover spreads.",
    },
    "complementary_bidding": {
        "min_tender_bids": 2,
        "description": "Requires >= 2 bids on the tender to evaluate complementary bidding gaps.",
    },
    "collusion_emergence": {
        "min_tender_bids": 2,
        "description": "Requires >= 2 bidders with prior co-bidding or department history.",
    },
}

BASE_DETECTOR_WEIGHTS: dict[str, float] = {
    "price_anomaly": 0.20,
    "repeated_winner": 0.18,
    "vendor_relation": 0.18,
    "bid_rotation": 0.14,
    "cover_bidding": 0.12,
    "complementary_bidding": 0.10,
    "collusion_emergence": 0.08,
}

STATISTICAL_DETECTORS: tuple[str, ...] = (
    "price_anomaly",
    "repeated_winner",
    "bid_rotation",
    "cover_bidding",
    "complementary_bidding",
)

GRAPH_DETECTORS: tuple[str, ...] = (
    "vendor_relation",
    "collusion_emergence",
)


def classify_risk_category(score: Optional[float], insufficient_data: bool = False) -> str:
    """Map 0–100 score to risk category, never treating insufficient data as low risk."""
    if insufficient_data or score is None:
        return "insufficient_data"
    if score >= RISK_CUTOFFS["critical"]:
        return "critical"
    if score >= RISK_CUTOFFS["high"]:
        return "high"
    if score >= RISK_CUTOFFS["medium"]:
        return "medium"
    return "low"


def normalize_available_weights(
    detector_availability: dict[str, dict[str, Any]],
    base_weights: Optional[dict[str, float]] = None,
) -> dict[str, float]:
    """
    Normalize detector weights strictly across detectors marked `available == True`
    so missing/unavailable detectors do not dilute active risk signals.
    """
    weights = base_weights or BASE_DETECTOR_WEIGHTS
    avail_keys = [k for k in weights if detector_availability.get(k, {}).get("available", False)]
    if not avail_keys:
        total = sum(weights.values()) or 1.0
        return {k: round(v / total, 4) for k, v in weights.items()}
    avail_total = sum(weights[k] for k in avail_keys) or 1.0
    return {
        k: round((weights[k] / avail_total) if k in avail_keys else 0.0, 4)
        for k in weights
    }


def compute_weighted_detector_score(
    sub_scores: dict[str, Optional[float]],
    detector_availability: dict[str, dict[str, Any]],
    base_weights: Optional[dict[str, float]] = None,
) -> tuple[Optional[float], dict[str, float]]:
    """
    Compute weighted score strictly from available detectors.
    Returns (None, weights) if no detector is available.
    """
    norm_w = normalize_available_weights(detector_availability, base_weights)
    avail_items = [
        (k, sub_scores[k], norm_w[k])
        for k in norm_w
        if detector_availability.get(k, {}).get("available", False) and sub_scores.get(k) is not None
    ]
    if not avail_items:
        return None, norm_w
    score = sum(float(val) * w for _, val, w in avail_items)
    return round(min(max(score, 0.0), 100.0), 2), norm_w


def compute_hybrid_risk_score(
    ml_model_score: float,
    relational_signal_score: float,
    sub_scores: dict[str, Optional[float]],
    relational_features: dict[str, float],
) -> tuple[float, str]:
    """
    Combine award-level ML probability with relational/graph/rigging evidence without
    suppressing strong relational signals when the award-only ML score is low.
    """
    rel_score = float(sub_scores.get("vendor_relation") or 0.0)
    emg_score = float(sub_scores.get("collusion_emergence") or 0.0)
    cov_score = float(sub_scores.get("cover_bidding") or 0.0)
    cmp_score = float(sub_scores.get("complementary_bidding") or 0.0)
    rel_ev = float(relational_features.get("vendor_relationship_evidence") or 0.0)
    co_bid = float(relational_features.get("co_bidding_frequency") or 0.0)

    strong_relational = (
        relational_signal_score >= 50.0
        or rel_score >= 50.0
        or emg_score >= 60.0
        or cov_score >= 65.0
        or cmp_score >= 65.0
        or rel_ev >= 0.70
        or co_bid >= 0.60
    )

    if strong_relational:
        blended = 0.25 * ml_model_score + 0.75 * relational_signal_score
        floor = relational_signal_score if relational_signal_score >= 70.0 else 0.0
        composite = max(ml_model_score, blended, floor)
        method = "hybrid_ml_plus_strong_relational_override"
    elif relational_signal_score > ml_model_score and relational_signal_score >= 30.0:
        composite = max(ml_model_score, 0.45 * ml_model_score + 0.55 * relational_signal_score)
        method = "hybrid_calibrated_xgb_plus_relational"
    else:
        composite = ml_model_score
        method = "calibrated_xgb_award_model"

    return round(min(max(composite, 0.0), 100.0), 2), method


def generate_investigation_alerts(
    sub_scores: dict[str, Optional[float]],
    detector_availability: dict[str, dict[str, Any]],
    relational_features: dict[str, float],
    insufficient_data: bool = False,
) -> list[dict[str, Any]]:
    """
    Generate independent evidence-based investigation alerts from observed
    relational, co-bidding, and statistical signals regardless of ML score.
    """
    if insufficient_data:
        return []

    alerts: list[dict[str, Any]] = []
    rel_score = float(sub_scores.get("vendor_relation") or 0.0)
    emg_score = float(sub_scores.get("collusion_emergence") or 0.0)
    cov_score = float(sub_scores.get("cover_bidding") or 0.0)
    cmp_score = float(sub_scores.get("complementary_bidding") or 0.0)
    rot_score = float(sub_scores.get("bid_rotation") or 0.0)
    prc_score = float(sub_scores.get("price_anomaly") or 0.0)
    win_score = float(sub_scores.get("repeated_winner") or 0.0)

    rel_ev = float(relational_features.get("vendor_relationship_evidence") or 0.0)
    co_bid = float(relational_features.get("co_bidding_frequency") or 0.0)
    jacc = float(relational_features.get("jaccard_similarity") or 0.0)
    dens = float(relational_features.get("community_density") or 0.0)

    if (detector_availability.get("vendor_relation", {}).get("available") and rel_score >= 45.0) or rel_ev >= 0.60:
        alerts.append({
            "alert_id": "DIRECT_CORPORATE_LINK",
            "severity": "critical" if (rel_score >= 70.0 or rel_ev >= 0.80) else "high",
            "category": "graph_relational",
            "title": "Observed Corporate Relationship Between Competing Bidders",
            "evidence": f"Vendor relationship detector={rel_score:.1f}/100; max link confidence={rel_ev:.2f}.",
            "recommended_action": "Verify beneficial ownership, shared directors, and conflict-of-interest declarations.",
        })

    if co_bid >= 0.50 or jacc >= 0.50 or dens >= 0.60:
        alerts.append({
            "alert_id": "HIGH_CO_BIDDING_CARTEL",
            "severity": "high" if (jacc >= 0.65 or co_bid >= 0.70) else "medium",
            "category": "graph_relational",
            "title": "Repeated Co-Bidding Cluster Detected",
            "evidence": f"Co-bidding freq={co_bid:.2f}, max Jaccard={jacc:.2f}, subgraph density={dens:.2f}.",
            "recommended_action": "Inspect historical co-bidding patterns in Collusion Network (BFS/DFS).",
        })

    if detector_availability.get("collusion_emergence", {}).get("available") and emg_score >= 55.0:
        alerts.append({
            "alert_id": "TEMPORAL_COLLUSION_EMERGENCE",
            "severity": "high" if emg_score >= 75.0 else "medium",
            "category": "graph_relational",
            "title": "Emerging Temporal Co-Bidding Synchronization",
            "evidence": f"Collusion emergence score={emg_score:.1f}/100 across prior tenders.",
            "recommended_action": "Review submission timestamps and rotating loss-leader participation.",
        })

    if (
        (detector_availability.get("cover_bidding", {}).get("available") and cov_score >= 60.0)
        or (detector_availability.get("complementary_bidding", {}).get("available") and cmp_score >= 60.0)
    ):
        alerts.append({
            "alert_id": "COVER_OR_COMPLEMENTARY_BIDDING",
            "severity": "high" if max(cov_score, cmp_score) >= 75.0 else "medium",
            "category": "statistical_rigging",
            "title": "Cover or Complementary Bid Pricing Pattern",
            "evidence": f"Cover bidding={cov_score:.1f}/100, Complementary bidding={cmp_score:.1f}/100.",
            "recommended_action": "Audit itemized BOQ line prices and bid submission metadata.",
        })

    if detector_availability.get("bid_rotation", {}).get("available") and rot_score >= 55.0:
        alerts.append({
            "alert_id": "CYCLICAL_BID_ROTATION",
            "severity": "high" if rot_score >= 75.0 else "medium",
            "category": "statistical_temporal",
            "title": "Cyclical Winner Rotation in Department",
            "evidence": f"Bid rotation detector={rot_score:.1f}/100 across department award sequence.",
            "recommended_action": "Compare winning sequence across adjacent tenders in the same department.",
        })

    if detector_availability.get("price_anomaly", {}).get("available") and prc_score >= 65.0:
        alerts.append({
            "alert_id": "PRICE_OUTLIER_SIGNAL",
            "severity": "high" if prc_score >= 80.0 else "medium",
            "category": "statistical_price",
            "title": "Statistical Bid Price Outlier",
            "evidence": f"Price anomaly detector={prc_score:.1f}/100 relative to prior category winning bids.",
            "recommended_action": "Benchmark winning bid against independent cost estimate.",
        })

    if detector_availability.get("repeated_winner", {}).get("available") and win_score >= 60.0:
        alerts.append({
            "alert_id": "REPEATED_WINNER_CONCENTRATION",
            "severity": "medium",
            "category": "statistical_concentration",
            "title": "High Department Award Concentration",
            "evidence": f"Repeated winner detector={win_score:.1f}/100.",
            "recommended_action": "Check sole-source justifications and qualification criteria.",
        })

    return alerts
