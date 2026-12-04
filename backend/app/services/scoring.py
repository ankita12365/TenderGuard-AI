"""
Composite Risk Scorer — TenderGuard AI.

Orchestrates the three ML detectors and writes a RiskAssessment record.

Public surface
--------------
  score_tender(tender_id, db)   → RiskAssessment ORM object (committed)
  batch_score(tender_ids, db)   → list[RiskAssessment]

Score pipeline
--------------
  1. Load Tender + Bids + win-history + VendorRelationships from the DB.
  2. Run PriceAnomalyDetector   → price_score  (0-100)
  3. Run RepeatedWinnerDetector → winner_score (0-100)
  4. Run VendorRelationDetector → relation_score (0-100)
  5. Composite = weighted average (weights from settings, documented below).
  6. Bucket into Low/Medium/High/Critical.
  7. Persist a RiskAssessment row + update Tender.risk_score.

Weight defaults (all tunable via env vars):
  SCORE_WEIGHT_PRICE_ANOMALY   = 0.40
  SCORE_WEIGHT_REPEATED_WINNER = 0.30
  SCORE_WEIGHT_VENDOR_RELATION = 0.30
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.tender import Tender, TenderCategory
from app.models.bid import Bid
from app.models.vendor_relationship import VendorRelationship
from app.models.risk_assessment import RiskAssessment, RiskCategory
from app.services.ml import (
    price_detector, winner_detector, relation_detector,
    rotation_detector, cover_detector, complementary_detector,
)

logger = logging.getLogger(__name__)

# Map composite 0-100 score → RiskCategory enum value
def _to_risk_category(composite: float) -> RiskCategory:
    if composite >= 76:
        return RiskCategory.CRITICAL
    if composite >= 51:
        return RiskCategory.HIGH
    if composite >= 26:
        return RiskCategory.MEDIUM
    return RiskCategory.LOW


# ---------------------------------------------------------------------------
# DB query helpers — return plain dicts so detectors stay DB-free
# ---------------------------------------------------------------------------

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


def _load_category_bids(category: Optional[str], db: Session) -> list[dict]:
    """All bids for tenders in the same category (historical population)."""
    q = (
        db.query(Bid.bid_amount, Bid.tender_id, Bid.vendor_id)
        .join(Tender, Tender.id == Bid.tender_id)
    )
    if category:
        q = q.filter(Tender.category == category)
    rows = q.all()
    return [{"bid_amount": r.bid_amount, "tender_id": r.tender_id,
             "vendor_id": r.vendor_id} for r in rows]


def _load_win_history(department: Optional[str], db: Session) -> list[dict]:
    """
    Recent awarded tenders in the same department, newest first, up to
    REPEATED_WINNER_WINDOW * 2 (detector slices to window internally).
    """
    limit = settings.REPEATED_WINNER_WINDOW * 2
    q = (
        db.query(Tender.id, Bid.vendor_id)
        .join(Bid, (Bid.tender_id == Tender.id) & (Bid.is_winner == True))  # noqa: E712
        .filter(Tender.status == "awarded")
    )
    if department:
        q = q.filter(Tender.department == department)
    rows = q.order_by(Tender.id.desc()).limit(limit).all()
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


# ---------------------------------------------------------------------------
# Core scoring function
# ---------------------------------------------------------------------------

def score_tender(tender_id: int, db: Session) -> Optional[RiskAssessment]:
    """
    Score a single tender and persist a RiskAssessment record.

    Returns the new RiskAssessment row, or None if the tender doesn't exist.
    Also updates Tender.risk_score in-place.
    """
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        logger.warning("score_tender: tender_id=%d not found", tender_id)
        return None

    # ── 1. Gather data ──────────────────────────────────────────────────
    category_str = (
        tender.category.value
        if hasattr(tender.category, "value")
        else str(tender.category)
        if tender.category else None
    )

    tender_bids    = _load_tender_bids(tender_id, db)
    category_bids  = _load_category_bids(category_str, db)
    win_history    = _load_win_history(tender.department, db)
    bidder_ids     = [b["vendor_id"] for b in tender_bids]
    relationships  = _load_relationships(bidder_ids, db)

    # Winning vendor from this tender's bids
    winning_vendor_id: Optional[int] = next(
        (b["vendor_id"] for b in tender_bids if b.get("is_winner")), None
    )

    # ── 2. Run detectors ────────────────────────────────────────────────
    price_score,    price_detail    = price_detector.score(
        tender_bids, category_bids
    )
    winner_score,   winner_detail   = winner_detector.score(
        winning_vendor_id, tender.department, win_history
    )
    relation_score, relation_detail = relation_detector.score(
        bidder_ids, relationships
    )
    rotation_score, rotation_detail = rotation_detector.score(
        winning_vendor_id, win_history
    )
    cover_score,    cover_detail    = cover_detector.score(
        tender_bids
    )
    comp_score,     comp_detail     = complementary_detector.score(
        tender_bids
    )

    # ── 3. Composite score calculation ──────────────────────────────────
    # Check if trained model is available (Part 1 hook)
    from app.services.trained_model import model_service
    feature_vector = {
        "price_anomaly":          price_score,
        "repeated_winner":        winner_score,
        "vendor_relation":        relation_score,
        "bid_rotation":           rotation_score,
        "cover_bidding":          cover_score,
        "complementary_bidding":  comp_score,
    }

    if model_service.is_loaded:
        composite = model_service.predict_composite_score(feature_vector)
        w_dict = {
            "price_anomaly": 0.25,
            "repeated_winner": 0.20,
            "vendor_relation": 0.20,
            "bid_rotation": 0.15,
            "cover_bidding": 0.10,
            "complementary_bidding": 0.10,
        }
    else:
        # Balanced 6-detector fallback weighting
        w_price  = settings.SCORE_WEIGHT_PRICE_ANOMALY
        w_winner = settings.SCORE_WEIGHT_REPEATED_WINNER
        w_rel    = settings.SCORE_WEIGHT_VENDOR_RELATION
        w_rot    = 0.20
        w_cov    = 0.15
        w_comp   = 0.15

        total_w = w_price + w_winner + w_rel + w_rot + w_cov + w_comp
        if total_w <= 0:
            total_w = 1.0

        composite = (
            price_score  * (w_price  / total_w) +
            winner_score * (w_winner / total_w) +
            relation_score * (w_rel  / total_w) +
            rotation_score * (w_rot  / total_w) +
            cover_score    * (w_cov  / total_w) +
            comp_score     * (w_comp / total_w)
        )
        w_dict = {
            "price_anomaly":          round(w_price  / total_w, 3),
            "repeated_winner":        round(w_winner / total_w, 3),
            "vendor_relation":        round(w_rel    / total_w, 3),
            "bid_rotation":           round(w_rot    / total_w, 3),
            "cover_bidding":          round(w_cov    / total_w, 3),
            "complementary_bidding":  round(w_comp   / total_w, 3),
        }

    composite = round(min(max(composite, 0.0), 100.0), 2)
    risk_cat  = _to_risk_category(composite)

    # ── 4. Determine top contributing factor ────────────────────────────
    sub_scores = {
        "price_anomaly":          round(price_score,    2),
        "repeated_winner":        round(winner_score,   2),
        "vendor_relation":        round(relation_score, 2),
        "bid_rotation":           round(rotation_score, 2),
        "cover_bidding":          round(cover_score,    2),
        "complementary_bidding":  round(comp_score,     2),
    }
    top_factor = max(sub_scores, key=lambda k: sub_scores[k])

    explanation = {
        "composite_score":  composite,
        "risk_category":    risk_cat.value,
        "sub_scores":       sub_scores,
        "weights":          w_dict,
        "top_factor":       top_factor,
        "detail": {
            "price_anomaly":          price_detail,
            "repeated_winner":        winner_detail,
            "vendor_relation":        relation_detail,
            "bid_rotation":           rotation_detail,
            "cover_bidding":          cover_detail,
            "complementary_bidding":  comp_detail,
        },
    }

    # ── 5. Persist RiskAssessment ────────────────────────────────────────
    # Convert composite 0-100 → 0.0-1.0 for the risk_score column
    risk_score_01 = round(composite / 100.0, 4)

    assessment = RiskAssessment(
        tender_id        = tender_id,
        risk_score       = risk_score_01,
        risk_category    = risk_cat,
        model_version    = settings.SCORING_MODEL_VERSION,
        explanation_json = json.dumps(explanation),
    )
    db.add(assessment)

    # Also update the denormalised risk_score on the Tender row itself
    tender.risk_score    = risk_score_01
    tender.anomaly_flags = json.dumps(
        [k for k, v in sub_scores.items() if v >= 50]
    )

    db.commit()
    db.refresh(assessment)

    logger.info(
        "Scored tender_id=%d → composite=%.1f (%s) top_factor=%s",
        tender_id, composite, risk_cat.value, top_factor,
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
