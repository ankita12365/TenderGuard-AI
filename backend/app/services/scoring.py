"""
Composite Risk Scorer — TenderGuard AI.

Orchestrates the 6 domain detectors + temporal collusion emergence + calibrated
XGBoost classifier (`TrainedModelService`) and persists a `RiskAssessment`.
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime
from typing import Optional

import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.risk_policy import (
    BASE_DETECTOR_WEIGHTS,
    DETECTOR_REQUIREMENTS,
    FLAG_THRESHOLD,
    GRAPH_DETECTORS,
    MIN_BIDS_FOR_SCORING,
    MIN_COMPLETENESS_PCT,
    RISK_CUTOFFS,
    STATISTICAL_DETECTORS,
    classify_risk_category,
    compute_hybrid_risk_score,
    compute_weighted_detector_score,
    generate_investigation_alerts,
    normalize_available_weights,
)
from app.models.tender import Tender
from app.models.bid import Bid
from app.models.vendor import Vendor
from app.models.vendor_relationship import VendorRelationship
from app.models.risk_assessment import RiskAssessment, RiskCategory
from app.services.collusion_graph import get_tender_emergence_score
from app.services.feature_pipeline import (
    WIN_HISTORY_WINDOW,
    compute_dept_history_metrics,
    compute_relational_features,
)
from app.services.ml import (
    price_detector, winner_detector, relation_detector,
    rotation_detector, cover_detector, complementary_detector,
)
from app.services.trained_model import model_service

logger = logging.getLogger(__name__)


def _to_risk_category(composite: Optional[float], insufficient_data: bool = False) -> RiskCategory:
    return RiskCategory(classify_risk_category(composite, insufficient_data=insufficient_data))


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


def _effective_tender_ts_expr():
    """Information availability timestamp: deadline -> published_date -> created_at."""
    return func.coalesce(Tender.deadline, Tender.published_date, Tender.created_at)


def _get_effective_timestamp(tender: Tender) -> Optional[datetime]:
    return tender.deadline or tender.published_date or tender.created_at


def _load_category_bids(
    category: Optional[str],
    db: Session,
    exclude_tender_id: Optional[int] = None,
    max_date: Optional[datetime] = None,
) -> list[dict]:
    """
    Historical winning bids in the same category strictly prior to `max_date`
    (matching the winning_amount population used during training, with no same-day leakage).
    """
    eff_ts = _effective_tender_ts_expr()
    q = (
        db.query(Bid.bid_amount, Bid.tender_id, Bid.vendor_id, Bid.is_winner)
        .join(Tender, Tender.id == Bid.tender_id)
    )
    if category:
        q = q.filter(Tender.category == category)
    if exclude_tender_id is not None:
        q = q.filter(Tender.id != exclude_tender_id)
    if max_date is not None:
        q = q.filter(eff_ts.isnot(None) & (eff_ts < max_date))
    rows = q.all()

    # Group by tender to select the winning bid per tender (matching training's winning_amount population)
    per_tender: dict[int, list[tuple[float, int, bool]]] = defaultdict(list)
    for amt, tid, vid, is_win in rows:
        if amt is not None:
            per_tender[tid].append((float(amt), vid, bool(is_win)))

    winning_rows: list[dict] = []
    for tid, bids in per_tender.items():
        winner = next((b for b in bids if b[2]), None) or min(bids, key=lambda b: b[0])
        winning_rows.append({"bid_amount": winner[0], "tender_id": tid, "vendor_id": winner[1]})
    return winning_rows


def _load_win_history(
    department: Optional[str],
    db: Session,
    exclude_tender_id: Optional[int] = None,
    max_date: Optional[datetime] = None,
) -> list[dict]:
    """
    Recent awarded tenders in the same department strictly prior to `max_date`,
    bounded to WIN_HISTORY_WINDOW (matching training's rolling window).
    """
    eff_ts = _effective_tender_ts_expr()
    limit = WIN_HISTORY_WINDOW
    q = (
        db.query(Tender.id, Bid.vendor_id, eff_ts.label("eff_ts"))
        .join(Bid, (Bid.tender_id == Tender.id) & (Bid.is_winner == True))  # noqa: E712
        .filter(Tender.status == "awarded")
    )
    if department:
        q = q.filter(Tender.department == department)
    if exclude_tender_id is not None:
        q = q.filter(Tender.id != exclude_tender_id)
    if max_date is not None:
        q = q.filter(eff_ts.isnot(None) & (eff_ts < max_date))
    rows = q.order_by(eff_ts.desc().nullslast(), Tender.id.desc()).limit(limit).all()
    # Return chronological order (oldest -> newest) for sequence-sensitive rotation/HHI metrics
    return [{"tender_id": r[0], "winning_vendor_id": r[1]} for r in reversed(rows)]


def _load_prior_bidder_tenders(
    bidder_ids: list[int],
    db: Session,
    exclude_tender_id: Optional[int] = None,
    max_date: Optional[datetime] = None,
) -> dict[int, set[int]]:
    """Load prior tender IDs participated in by each bidder strictly before `max_date`."""
    if not bidder_ids:
        return {}
    eff_ts = _effective_tender_ts_expr()
    q = (
        db.query(Bid.vendor_id, Bid.tender_id)
        .join(Tender, Tender.id == Bid.tender_id)
        .filter(Bid.vendor_id.in_(set(bidder_ids)))
    )
    if exclude_tender_id is not None:
        q = q.filter(Tender.id != exclude_tender_id)
    if max_date is not None:
        q = q.filter(eff_ts.isnot(None) & (eff_ts < max_date))
    out: dict[int, set[int]] = defaultdict(set)
    for vid, tid in q.all():
        out[vid].add(tid)
    return out


def _load_relationships(
    vendor_ids: list[int],
    db: Session,
    max_date: Optional[datetime] = None,
) -> list[dict]:
    """All VendorRelationship rows observed up to `max_date` where at least one party is in vendor_ids."""
    if not vendor_ids:
        return []
    id_set = set(vendor_ids)
    q = db.query(VendorRelationship).filter(
        VendorRelationship.vendor_a_id.in_(id_set)
        | VendorRelationship.vendor_b_id.in_(id_set)
    )
    if max_date is not None:
        max_d = max_date.date() if hasattr(max_date, "date") else max_date
        obs_date = func.coalesce(VendorRelationship.first_observed, VendorRelationship.last_observed)
        q = q.filter(
            (obs_date.isnot(None) & (obs_date <= max_d))
            | (obs_date.is_(None) & ((VendorRelationship.created_at.is_(None)) | (VendorRelationship.created_at <= max_date)))
        )
    rows = q.all()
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
    insufficient_data = bid_count < MIN_BIDS_FOR_SCORING or completeness_pct < MIN_COMPLETENESS_PCT

    missing_items = []
    if bid_count < MIN_BIDS_FOR_SCORING:
        missing_items.append(f"Need at least {MIN_BIDS_FOR_SCORING} bids for competitive comparison (found {bid_count}).")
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

    effective_ts  = _get_effective_timestamp(tender)
    tender_bids   = _load_tender_bids(tender_id, db)
    category_bids = _load_category_bids(
        category_str, db, exclude_tender_id=tender_id, max_date=effective_ts
    )
    win_history   = _load_win_history(
        tender.department, db, exclude_tender_id=tender_id, max_date=effective_ts
    )
    bidder_ids    = [b["vendor_id"] for b in tender_bids]
    relationships = _load_relationships(bidder_ids, db, max_date=effective_ts)
    prior_bidder_tenders = _load_prior_bidder_tenders(
        bidder_ids, db, exclude_tender_id=tender_id, max_date=effective_ts
    )
    bidder_vendors = (
        db.query(Vendor.id, Vendor.directors, Vendor.address)
        .filter(Vendor.id.in_(set(bidder_ids)))
        .all()
        if bidder_ids else []
    )
    ownership_verified_vendors = sum(
        1 for _, dirs, addr in bidder_vendors
        if (dirs and str(dirs).strip() not in ("", "[]", "null")) or (addr and str(addr).strip() != "")
    )
    ownership_data_collected = (ownership_verified_vendors >= 2) or (len(relationships) > 0)

    data_completeness = _compute_data_completeness(tender, tender_bids, relationships)

    winning_vendor_id: Optional[int] = next(
        (b["vendor_id"] for b in tender_bids if b.get("is_winner")), None
    )

    # ── Run all 6 domain detectors + temporal collusion emergence ────────
    price_score,    price_detail    = price_detector.score(tender_bids, category_bids, estimated_value=tender.estimated_value)
    winner_score,   winner_detail   = winner_detector.score(winning_vendor_id, tender.department, win_history)
    relation_score, relation_detail = relation_detector.score(bidder_ids, relationships)
    rotation_score, rotation_detail = rotation_detector.score(winning_vendor_id, win_history)
    cover_score,    cover_detail    = cover_detector.score(tender_bids)
    comp_score,     comp_detail     = complementary_detector.score(tender_bids)
    emergence_score, emergence_detail = get_tender_emergence_score(
        bidder_ids, tender.department, db, max_date=effective_ts
    )

    req_p = DETECTOR_REQUIREMENTS["price_anomaly"]
    req_w = DETECTOR_REQUIREMENTS["repeated_winner"]
    req_r = DETECTOR_REQUIREMENTS["vendor_relation"]
    req_rot = DETECTOR_REQUIREMENTS["bid_rotation"]
    req_cov = DETECTOR_REQUIREMENTS["cover_bidding"]
    req_cmp = DETECTOR_REQUIREMENTS["complementary_bidding"]
    req_emg = DETECTOR_REQUIREMENTS["collusion_emergence"]

    has_price_inputs = len(tender_bids) >= req_p["min_tender_bids"] and (
        len(category_bids) >= req_p["min_category_history_z"]
        or (tender.estimated_value is not None and tender.estimated_value > 0)
    )
    detector_availability = {
        "price_anomaly": {
            "available": has_price_inputs,
            "status": "available" if has_price_inputs else "unavailable",
            "method": price_detail.get("method", "insufficient_history"),
            "sample_count": len(category_bids),
            "reason": None if has_price_inputs else req_p["description"],
        },
        "repeated_winner": {
            "available": winning_vendor_id is not None and len(win_history) >= req_w["min_win_history"],
            "status": "available" if (winning_vendor_id is not None and len(win_history) >= req_w["min_win_history"]) else "unavailable",
            "sample_count": len(win_history),
            "reason": None if (winning_vendor_id and len(win_history) >= req_w["min_win_history"]) else req_w["description"],
        },
        "vendor_relation": {
            "available": len(bidder_ids) >= req_r["min_tender_bids"] and ownership_data_collected,
            "status": "available" if (len(bidder_ids) >= req_r["min_tender_bids"] and ownership_data_collected) else "unavailable",
            "ownership_verified": ownership_data_collected,
            "ownership_verified_vendors": ownership_verified_vendors,
            "sample_count": len(relationships),
            "reason": (
                None if (len(bidder_ids) >= req_r["min_tender_bids"] and ownership_data_collected)
                else (
                    req_r["description"] if len(bidder_ids) < req_r["min_tender_bids"]
                    else "Insufficient ownership/director metadata for participating vendors."
                )
            ),
        },
        "bid_rotation": {
            "available": len(win_history) >= req_rot["min_win_history"] and winning_vendor_id is not None,
            "status": "available" if (len(win_history) >= req_rot["min_win_history"] and winning_vendor_id is not None) else "unavailable",
            "sample_count": len(win_history),
            "reason": None if (len(win_history) >= req_rot["min_win_history"] and winning_vendor_id) else req_rot["description"],
        },
        "cover_bidding": {
            "available": len(tender_bids) >= req_cov["min_tender_bids"],
            "status": "available" if len(tender_bids) >= req_cov["min_tender_bids"] else "unavailable",
            "sample_count": len(tender_bids),
            "reason": None if len(tender_bids) >= req_cov["min_tender_bids"] else req_cov["description"],
        },
        "complementary_bidding": {
            "available": len(tender_bids) >= req_cmp["min_tender_bids"],
            "status": "available" if len(tender_bids) >= req_cmp["min_tender_bids"] else "unavailable",
            "sample_count": len(tender_bids),
            "reason": None if len(tender_bids) >= req_cmp["min_tender_bids"] else req_cmp["description"],
        },
        "collusion_emergence": {
            "available": bool(emergence_detail.get("available", False)),
            "status": "available" if bool(emergence_detail.get("available", False)) else "unavailable",
            "sample_count": int(emergence_detail.get("pairs_evaluated", 0)),
            "reason": emergence_detail.get("reason") or req_emg["description"],
        },
    }

    raw_scores = {
        "price_anomaly":          round(price_score, 2),
        "repeated_winner":        round(winner_score, 2),
        "vendor_relation":        round(relation_score, 2),
        "bid_rotation":           round(rotation_score, 2),
        "cover_bidding":          round(cover_score, 2),
        "complementary_bidding":  round(comp_score, 2),
        "collusion_emergence":    round(emergence_score, 2),
    }
    # Return None (unavailable) rather than 0.0 when required detector inputs are missing
    sub_scores: dict[str, Optional[float]] = {
        k: (raw_scores[k] if detector_availability[k]["available"] else None)
        for k in raw_scores
    }

    # ── Composite score + TreeSHAP local explanation ─────────────────────
    shap_local: dict = {"available": False, "method": "unavailable", "scope": "ml_base_model_only", "contributions": {}, "base_value": 0.0}
    ml_features_used: dict[str, float] = {}
    ml_model_score: Optional[float] = None
    relational_features = compute_relational_features(bidder_ids, prior_bidder_tenders, relationships)
    relational_signal_score: float = 0.0
    w_dict = normalize_available_weights(detector_availability, BASE_DETECTOR_WEIGHTS)

    if data_completeness["insufficient_data"]:
        composite: Optional[float] = None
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
        prior_winner_seq = [h.get("winning_vendor_id") for h in win_history]
        win_rate, hhi, rot_freq = compute_dept_history_metrics(prior_winner_seq, winning_vendor_id)

        ml_features_used = model_service.build_v3_features(
            winning_amount=win_amt, min_bid=min_bid_v, max_bid=max_bid_v,
            bid_count=len(tender_bids), bid_spread=bid_spread_v,
            win_rate_dept=win_rate, category_median=cat_median, category_std=cat_std,
            historical_concentration=hhi, bid_rotation_frequency=rot_freq,
        )
        ml_model_score = model_service.predict_composite_score(ml_features_used)
        shap_local = model_service.explain_local(ml_features_used)

        relational_graph_composite = 100.0 * (
            0.35 * relational_features["vendor_relationship_evidence"]
            + 0.25 * relational_features["co_bidding_frequency"]
            + 0.20 * relational_features["jaccard_similarity"]
            + 0.20 * relational_features["community_density"]
        )
        rel_v = float(sub_scores.get("vendor_relation") or 0.0)
        emg_v = float(sub_scores.get("collusion_emergence") or 0.0)
        cov_v = float(sub_scores.get("cover_bidding") or 0.0)
        cmp_v = float(sub_scores.get("complementary_bidding") or 0.0)
        corroborated_rel = (
            min(100.0, rel_v + 0.50 * max(cov_v, cmp_v, emg_v))
            if rel_v >= 45.0
            else rel_v
        )
        relational_signal_score = round(max(
            corroborated_rel,
            relational_graph_composite,
            0.70 * emg_v + 0.30 * rel_v,
            0.55 * cov_v + 0.45 * cmp_v if (cov_v >= 55.0 or cmp_v >= 55.0) else 0.0,
        ), 2)
        composite, scoring_method = compute_hybrid_risk_score(
            ml_model_score=ml_model_score,
            relational_signal_score=relational_signal_score,
            sub_scores=sub_scores,
            relational_features=relational_features,
        )
    else:
        custom_weights = {
            **BASE_DETECTOR_WEIGHTS,
            "price_anomaly": settings.SCORE_WEIGHT_PRICE_ANOMALY,
            "repeated_winner": settings.SCORE_WEIGHT_REPEATED_WINNER,
            "vendor_relation": settings.SCORE_WEIGHT_VENDOR_RELATION,
        }
        composite, w_dict = compute_weighted_detector_score(sub_scores, detector_availability, custom_weights)
        scoring_method = "weighted_available_detectors_fallback"

    risk_cat = _to_risk_category(composite, insufficient_data=data_completeness["insufficient_data"])

    # Separate statistical risk, graph risk, and independent alerts
    stat_avail = [sub_scores[k] for k in STATISTICAL_DETECTORS if sub_scores.get(k) is not None]
    statistical_risk_score = round(sum(stat_avail) / len(stat_avail), 2) if stat_avail else None

    graph_avail = [sub_scores[k] for k in GRAPH_DETECTORS if sub_scores.get(k) is not None]
    graph_base = max(graph_avail) if graph_avail else None
    graph_obs = 100.0 * max(
        relational_features.get("vendor_relationship_evidence", 0.0),
        relational_features.get("co_bidding_frequency", 0.0),
        relational_features.get("jaccard_similarity", 0.0),
    )
    graph_risk_score = (
        round(max(graph_base or 0.0, graph_obs), 2)
        if (graph_base is not None or graph_obs > 0.0)
        else None
    )

    available_scores = {k: v for k, v in sub_scores.items() if v is not None}
    top_factor = max(available_scores, key=lambda k: available_scores[k]) if available_scores else "none"

    investigation_alerts = generate_investigation_alerts(
        sub_scores=sub_scores,
        detector_availability=detector_availability,
        relational_features=relational_features,
        insufficient_data=data_completeness["insufficient_data"],
    )

    explanation = {
        "composite_score":         composite,
        "ml_model_score":          ml_model_score,
        "statistical_risk_score":  statistical_risk_score,
        "graph_risk_score":        graph_risk_score,
        "relational_signal_score": relational_signal_score,
        "risk_category":           risk_cat.value,
        "assessment_status":       "insufficient_data" if data_completeness["insufficient_data"] else "complete",
        "scoring_method":          scoring_method,
        "sub_scores":              sub_scores,
        "weights":                 w_dict,
        "top_factor":              top_factor,
        "risk_cutoffs":            RISK_CUTOFFS,
        "data_completeness":       data_completeness,
        "detector_availability":   detector_availability,
        "risk_dimensions": {
            "ml_risk": {
                "score": ml_model_score,
                "available": ml_model_score is not None,
                "model_version": model_service.get_metadata().get("model_version", settings.SCORING_MODEL_VERSION),
                "scope": "award_level_calibrated_xgb",
            },
            "statistical_risk": {
                "score": statistical_risk_score,
                "available": statistical_risk_score is not None,
                "detectors": list(STATISTICAL_DETECTORS),
            },
            "graph_risk": {
                "score": graph_risk_score,
                "available": graph_risk_score is not None,
                "detectors": list(GRAPH_DETECTORS),
                "relational_features": relational_features,
            },
            "data_availability": {
                "completeness_pct": data_completeness["completeness_pct"],
                "insufficient_data": data_completeness["insufficient_data"],
                "available_detectors": sum(1 for v in detector_availability.values() if v["available"]),
                "total_detectors": len(detector_availability),
                "missing_items": data_completeness["missing_items"],
            },
            "final_risk": {
                "score": None if data_completeness["insufficient_data"] else composite,
                "category": risk_cat.value,
                "reliable": not data_completeness["insufficient_data"],
                "scoring_method": scoring_method,
            },
        },
        "investigation_alerts":    investigation_alerts,
        "ml_features":             ml_features_used,
        "relational_features":     relational_features,
        "shap_local":              shap_local,
        "score_breakdown_note":    (
            "ml_model_score and shap_local reflect the calibrated XGBoost ML classifier only; "
            "statistical_risk_score and graph_risk_score are reported separately; "
            "composite_score is the final hybrid risk score combining ML probability with "
            "observed relational, co-bidding, and rigging detectors without suppressing strong relational evidence."
        ),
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
        explanation["insufficient_data_reason"] = (
            "Insufficient data for reliable risk prediction: "
            + "; ".join(data_completeness["missing_items"])
        )

    risk_score_01 = round((composite or 0.0) / 100.0, 4)

    assessment = RiskAssessment(
        tender_id        = tender_id,
        risk_score       = risk_score_01,
        risk_category    = risk_cat,
        model_version    = model_service.get_metadata().get("model_version", settings.SCORING_MODEL_VERSION),
        explanation_json = json.dumps(explanation),
    )
    db.add(assessment)

    tender.risk_score    = None if data_completeness["insufficient_data"] else risk_score_01
    tender.anomaly_flags = json.dumps(
        [k for k, v in sub_scores.items() if v is not None and v >= FLAG_THRESHOLD]
    )

    db.commit()
    db.refresh(assessment)

    logger.info(
        "Scored tender_id=%d -> composite=%s (%s) alerts=%d top_factor=%s",
        tender_id, composite, explanation["risk_category"], len(investigation_alerts), top_factor,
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
