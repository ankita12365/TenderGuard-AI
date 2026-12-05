"""
Composite Risk Scorer — TenderGuard AI.

Orchestrates the 6 domain detectors + temporal collusion emergence + calibrated
XGBoost classifier (`TrainedModelService`) and persists a `RiskAssessment`.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Optional

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.tender import Tender
from app.models.bid import Bid
from app.models.vendor_relationship import VendorRelationship
from app.models.risk_assessment import RiskAssessment, RiskCategory
from app.services.collusion_graph import get_tender_emergence_score
from app.services.ml import (
    price_detector, winner_detector, relation_detector,
    rotation_detector, cover_detector, complementary_detector,
)
from app.services.trained_model import model_service

logger = logging.getLogger(__name__)


def _to_risk_category(composite: float) -> RiskCategory:
    if composite >= 76:
        return RiskCategory.CRITICAL
    if composite >= 51:
        return RiskCategory.HIGH
    if composite >= 26:
        return RiskCategory.MEDIUM
    return RiskCategory.LOW


def _load_tender_bids(tender_id: int, db: Session) -> list[dict]:
    rows = db.query(Bid).filter(Bid.tender_id == tender_id).all()
    return [
        {
            "tender_id":       r.tender_id,
            "vendor_id":       r.vendor_id,
            "bid_amount":      r.bid_amount,
            "is_winner":       r.is_winner,
            "technical_score": r.technical_score,
            "financial_score": r.financial_score,
        }
        for r in rows
    ]


def _load_category_bids(
    category: Optional[str],
    db: Session,
    exclude_tender_id: Optional[int] = None,
    max_date: Optional[datetime] = None,
) -> list[dict]:
    """
    Historical bids in the same category strictly prior to `max_date`
    (prevents future-tender leakage at scoring time).
    """
    q = (
        db.query(Bid.bid_amount, Bid.tender_id, Bid.vendor_id)
        .join(Tender, Tender.id == Bid.tender_id)
    )
    if category:
        q = q.filter(Tender.category == category)
    if exclude_tender_id is not None:
        q = q.filter(Tender.id != exclude_tender_id)
    if max_date is not None:
        q = q.filter((Tender.published_date.is_(None)) | (Tender.published_date <= max_date))
    rows = q.all()
    return [
        {"bid_amount": r.bid_amount, "tender_id": r.tender_id, "vendor_id": r.vendor_id}
        for r in rows
    ]


def _load_win_history(
    department: Optional[str],
    db: Session,
    exclude_tender_id: Optional[int] = None,
    max_date: Optional[datetime] = None,
) -> list[dict]:
    """
    Recent awarded tenders in the same department up to `max_date`, newest first.
    """
    limit = settings.REPEATED_WINNER_WINDOW * 2
    q = (
        db.query(Tender.id, Bid.vendor_id)
        .join(Bid, (Bid.tender_id == Tender.id) & (Bid.is_winner == True))  # noqa: E712
        .filter(Tender.status == "awarded")
    )
    if department:
        q = q.filter(Tender.department == department)
    if exclude_tender_id is not None:
        q = q.filter(Tender.id != exclude_tender_id)
    if max_date is not None:
        q = q.filter((Tender.published_date.is_(None)) | (Tender.published_date <= max_date))
    rows = q.order_by(Tender.published_date.desc().nullslast(), Tender.id.desc()).limit(limit).all()
    return [{"tender_id": r[0], "winning_vendor_id": r[1]} for r in rows]


def _load_relationships(vendor_ids: list[int], db: Session) -> list[dict]:
    """All VendorRelationship rows where at least one party is in vendor_ids."""
    if not vendor_ids:
        return []
    id_set = set(vendor_ids)
    rows = (
        db.query(VendorRelationship)
        .filter(
            VendorRelationship.vendor_a_id.in_(id_set)
            | VendorRelationship.vendor_b_id.in_(id_set)
        )
        .all()
    )
    return [
        {
            "vendor_a_id":       r.vendor_a_id,
            "vendor_b_id":       r.vendor_b_id,
            "relationship_type": r.relationship_type.value
                                 if hasattr(r.relationship_type, "value")
                                 else str(r.relationship_type),
            "confidence_score":  r.confidence_score,
        }
        for r in rows
    ]


def _compute_data_completeness(
    tender: Tender,
    tender_bids: list[dict],
    relationships: list[dict],
) -> dict:
    """
    Five binary completeness signals (20 pts each).
    insufficient_data = bid_count < 2 OR completeness_pct < 40.
    """
    has_bids                 = len(tender_bids) > 0
    bid_count                = len(tender_bids)
    has_vendor_relationships = len(relationships) > 0
    has_description          = bool(getattr(tender, "description", None))
    has_estimated_value      = bool(
        getattr(tender, "estimated_value", None)
        and tender.estimated_value > 0
    )
    has_dates                = bool(
        getattr(tender, "published_date", None)
        and getattr(tender, "deadline", None)
    )

    signals = [
        has_bids,
        has_vendor_relationships,
        has_description,
        has_estimated_value,
        has_dates,
    ]
    completeness_pct = round(sum(1 for s in signals if s) * 20.0, 1)
    insufficient_data = bid_count < 2 or completeness_pct < 40.0

    missing_items = []
    if bid_count < 2:
        missing_items.append(f"Need at least 2 bids for competitive comparison (found {bid_count}).")
    if not has_estimated_value:
        missing_items.append("Estimated value missing or <= 0.")
    if not has_dates:
        missing_items.append("Published date and/or deadline missing.")
    if not has_description:
        missing_items.append("Tender specification description missing.")

    return {
        "has_bids":                 has_bids,
        "bid_count":                bid_count,
        "has_vendor_relationships": has_vendor_relationships,
        "has_description":          has_description,
        "has_estimated_value":      has_estimated_value,
        "has_dates":                has_dates,
        "completeness_pct":         completeness_pct,
        "insufficient_data":        insufficient_data,
        "missing_items":            missing_items,
    }


def score_tender(tender_id: int, db: Session) -> Optional[RiskAssessment]:
    """
    Score a single tender and persist a RiskAssessment record.
    Returns the new RiskAssessment row, or None if the tender doesn't exist.
    """
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        logger.warning("score_tender: tender_id=%d not found", tender_id)
        return None

    category_str = (
        tender.category.value
        if hasattr(tender.category, "value")
        else str(tender.category)
        if tender.category else None
    )

    tender_bids   = _load_tender_bids(tender_id, db)
    category_bids = _load_category_bids(
        category_str, db, exclude_tender_id=tender_id, max_date=tender.published_date
    )
    win_history   = _load_win_history(
        tender.department, db, exclude_tender_id=tender_id, max_date=tender.published_date
    )
    bidder_ids    = [b["vendor_id"] for b in tender_bids]
    relationships = _load_relationships(bidder_ids, db)

    data_completeness = _compute_data_completeness(tender, tender_bids, relationships)

    winning_vendor_id: Optional[int] = next(
        (b["vendor_id"] for b in tender_bids if b.get("is_winner")), None
    )

    # ── Run all 6 domain detectors + temporal collusion emergence ────────
    price_score,    price_detail    = price_detector.score(tender_bids, category_bids)
    winner_score,   winner_detail   = winner_detector.score(winning_vendor_id, tender.department, win_history)
    relation_score, relation_detail = relation_detector.score(bidder_ids, relationships)
    rotation_score, rotation_detail = rotation_detector.score(winning_vendor_id, win_history)
    cover_score,    cover_detail    = cover_detector.score(tender_bids)
    comp_score,     comp_detail     = complementary_detector.score(tender_bids)
    emergence_score, emergence_detail = get_tender_emergence_score(
        bidder_ids, tender.department, db, max_date=tender.published_date
    )

    detector_availability = {
        "price_anomaly": {
            "available": len(tender_bids) >= 1,
            "method": "isolation_forest" if len(category_bids) >= 6 else ("z_score_fallback" if len(category_bids) >= 2 else "insufficient_history"),
            "sample_count": len(category_bids),
        },
        "repeated_winner": {
            "available": winning_vendor_id is not None and len(win_history) >= 1,
            "sample_count": len(win_history),
            "reason": None if (winning_vendor_id and win_history) else "Requires awarded tender history in department.",
        },
        "vendor_relation": {
            "available": len(bidder_ids) >= 2,
            "sample_count": len(relationships),
            "reason": None if len(bidder_ids) >= 2 else "Requires at least 2 bidders.",
        },
        "bid_rotation": {
            "available": len(win_history) >= 4 and winning_vendor_id is not None,
            "sample_count": len(win_history),
            "reason": None if (len(win_history) >= 4 and winning_vendor_id) else "Requires >= 4 awarded tenders in department.",
        },
        "cover_bidding": {
            "available": len(tender_bids) >= 2,
            "sample_count": len(tender_bids),
            "reason": None if len(tender_bids) >= 2 else "Requires >= 2 bids.",
        },
        "complementary_bidding": {
            "available": len(tender_bids) >= 2,
            "sample_count": len(tender_bids),
            "reason": None if len(tender_bids) >= 2 else "Requires >= 2 bids.",
        },
        "collusion_emergence": {
            "available": bool(emergence_detail.get("available", False)),
            "sample_count": int(emergence_detail.get("pairs_evaluated", 0)),
            "reason": emergence_detail.get("reason"),
        },
    }

    # ── Composite score + TreeSHAP local explanation ─────────────────────
    shap_local: dict = {"available": False, "method": "unavailable", "contributions": {}, "base_value": 0.0}
    ml_features_used: dict[str, float] = {}

    if data_completeness["insufficient_data"]:
        composite = 0.0
        w_dict = {
            "price_anomaly": 0.20, "repeated_winner": 0.18, "vendor_relation": 0.18,
            "bid_rotation": 0.14, "cover_bidding": 0.12, "complementary_bidding": 0.10,
            "collusion_emergence": 0.08,
        }
        scoring_method = "insufficient_data_short_circuit"
    elif model_service.is_loaded and model_service.is_v3:
        all_amounts  = [b["bid_amount"] for b in tender_bids if b.get("bid_amount")]
        min_bid_v    = min(all_amounts) if all_amounts else 1.0
        max_bid_v    = max(all_amounts) if all_amounts else min_bid_v
        win_amt      = next((b["bid_amount"] for b in tender_bids if b.get("is_winner")), min_bid_v)
        bid_spread_v = max_bid_v - min_bid_v
        cat_amounts  = [b["bid_amount"] for b in category_bids if b.get("bid_amount")]
        cat_median   = float(np.median(cat_amounts)) if cat_amounts else win_amt
        cat_std      = float(np.std(cat_amounts)) if len(cat_amounts) > 1 else 1.0
        dept_wins    = sum(1 for h in win_history if h.get("winning_vendor_id") == winning_vendor_id)
        win_rate     = dept_wins / max(1, len(win_history))

        ml_features_used = model_service.build_v3_features(
            winning_amount=win_amt, min_bid=min_bid_v, max_bid=max_bid_v,
            bid_count=len(tender_bids), bid_spread=bid_spread_v,
            win_rate_dept=win_rate, category_median=cat_median, category_std=cat_std,
        )
        ml_score = model_service.predict_composite_score(ml_features_used)
        shap_local = model_service.explain_local(ml_features_used)

        # Combine calibrated ML probability with observed relational/rigging signals
        # (since offline historical CSV lacks corporate relationship graph edges)
        relational_signal = max(
            relation_score,
            0.70 * emergence_score + 0.30 * relation_score,
            0.55 * cover_score + 0.45 * comp_score if (cover_score >= 55 or comp_score >= 55) else 0.0,
        )
        if relational_signal > ml_score and (relation_score >= 30 or emergence_score >= 45 or cover_score >= 55 or comp_score >= 55):
            composite = 0.55 * ml_score + 0.45 * relational_signal
        else:
            composite = ml_score

        w_dict = {
            "price_anomaly": 0.20, "repeated_winner": 0.18, "vendor_relation": 0.18,
            "bid_rotation": 0.14, "cover_bidding": 0.12, "complementary_bidding": 0.10,
            "collusion_emergence": 0.08,
        }
        scoring_method = "calibrated_xgb_v3_plus_relational_detectors"
    else:
        w_price = settings.SCORE_WEIGHT_PRICE_ANOMALY
        w_winner = settings.SCORE_WEIGHT_REPEATED_WINNER
        w_rel = settings.SCORE_WEIGHT_VENDOR_RELATION
        w_rot, w_cov, w_comp, w_emg = 0.14, 0.12, 0.10, 0.08
        total_w = w_price + w_winner + w_rel + w_rot + w_cov + w_comp + w_emg
        composite = (
            price_score     * (w_price  / total_w) +
            winner_score    * (w_winner / total_w) +
            relation_score  * (w_rel    / total_w) +
            rotation_score  * (w_rot    / total_w) +
            cover_score     * (w_cov    / total_w) +
            comp_score      * (w_comp   / total_w) +
            emergence_score * (w_emg    / total_w)
        )
        w_dict = {
            "price_anomaly":         round(w_price  / total_w, 3),
            "repeated_winner":       round(w_winner / total_w, 3),
            "vendor_relation":       round(w_rel    / total_w, 3),
            "bid_rotation":          round(w_rot    / total_w, 3),
            "cover_bidding":         round(w_cov    / total_w, 3),
            "complementary_bidding": round(w_comp   / total_w, 3),
            "collusion_emergence":   round(w_emg    / total_w, 3),
        }
        scoring_method = "weighted_7_detector_fallback"

    composite = round(min(max(composite, 0.0), 100.0), 2)
    risk_cat = _to_risk_category(composite)

    sub_scores = {
        "price_anomaly":          round(price_score, 2),
        "repeated_winner":        round(winner_score, 2),
        "vendor_relation":        round(relation_score, 2),
        "bid_rotation":           round(rotation_score, 2),
        "cover_bidding":          round(cover_score, 2),
        "complementary_bidding":  round(comp_score, 2),
        "collusion_emergence":    round(emergence_score, 2),
    }
    top_factor = max(sub_scores, key=lambda k: sub_scores[k])

    explanation = {
        "composite_score":       composite,
        "risk_category":         risk_cat.value,
        "scoring_method":        scoring_method,
        "sub_scores":            sub_scores,
        "weights":               w_dict,
        "top_factor":            top_factor,
        "data_completeness":     data_completeness,
        "detector_availability": detector_availability,
        "ml_features":           ml_features_used,
        "shap_local":            shap_local,
        "limitations": [
            "Risk scores represent statistical indicators for human audit triage, not proof of corruption or illegal conduct.",
            "Detector accuracy depends on complete bid tables, historical awards, and verified corporate relationship records.",
        ],
        "detail": {
            "price_anomaly":          price_detail,
            "repeated_winner":        winner_detail,
            "vendor_relation":        relation_detail,
            "bid_rotation":           rotation_detail,
            "cover_bidding":          cover_detail,
            "complementary_bidding":  comp_detail,
            "collusion_emergence":    emergence_detail,
        },
    }

    if data_completeness["insufficient_data"]:
        risk_cat = RiskCategory.LOW
        explanation["risk_category"] = "insufficient_data"
        explanation["insufficient_data_reason"] = (
            "Insufficient data for reliable risk prediction: "
            + "; ".join(data_completeness["missing_items"])
        )

    risk_score_01 = round(composite / 100.0, 4)

    assessment = RiskAssessment(
        tender_id        = tender_id,
        risk_score       = risk_score_01,
        risk_category    = risk_cat,
        model_version    = model_service.get_metadata().get("model_version", settings.SCORING_MODEL_VERSION),
        explanation_json = json.dumps(explanation),
    )
    db.add(assessment)

    tender.risk_score    = risk_score_01
    tender.anomaly_flags = json.dumps(
        [k for k, v in sub_scores.items() if v >= 50]
    )

    db.commit()
    db.refresh(assessment)

    logger.info(
        "Scored tender_id=%d -> composite=%.1f (%s) top_factor=%s",
        tender_id, composite, explanation["risk_category"], top_factor,
    )
    return assessment


def batch_score(
    tender_ids: list[int],
    db: Session,
) -> list[RiskAssessment]:
    """Score multiple tenders. Skips any that don't exist. Returns results in order."""
    results: list[RiskAssessment] = []
    for tid in tender_ids:
        try:
            ra = score_tender(tid, db)
            if ra:
                results.append(ra)
        except Exception:
            logger.exception("batch_score: error scoring tender_id=%d — skipping", tid)
    return results
