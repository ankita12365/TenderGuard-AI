from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user, require_admin
from app.models.tender import Tender
from app.schemas.tender import TenderCreate, TenderRead, TenderListItem, TenderUpdate
from app.schemas.nlp import TenderNLPResponse, NLPResult
from app.services.nlp import nlp_service

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Helper — run NLP and persist result on an already-flushed Tender
# ---------------------------------------------------------------------------

def _run_nlp(tender: Tender) -> None:
    """
    Extract entities from whatever text is available on *tender* and store
    the JSON result in tender.nlp_result + the human summary in tender.nlp_summary.

    Uses description first; falls back to extracted_text (PDF ingestion).
    Silently skips if neither field has content — no text, no extraction.
    """
    text = tender.description or tender.extracted_text or ""
    if not text.strip():
        return
    try:
        result = nlp_service.extract(text)
        tender.nlp_result  = result.to_json()
        tender.nlp_summary = result.summary
    except Exception:
        logger.exception("NLP extraction failed for tender_id=%s — skipping.", tender.id)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("", response_model=List[TenderListItem])
def list_tenders(
    skip:     int = Query(0,  ge=0),
    limit:    int = Query(20, ge=1, le=200),
    category: Optional[str] = Query(None),
    db:       Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Paginated list of tenders (lightweight)."""
    q = db.query(Tender)
    if category and category.lower() != "all":
        q = q.filter(Tender.category == category.lower())
    return q.order_by(Tender.id.desc()).offset(skip).limit(limit).all()


@router.get("/compare")
def compare_tenders_side_by_side(
    tender_ids: str = Query(..., description="Comma-separated tender IDs (2–4)"),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Side-by-side Intelligent Tender Comparison:
    pricing deviations, bidders, winners, common vendors, corporate ownership links,
    and TF-IDF cosine document similarity.
    """
    from app.models.bid import Bid
    from app.models.vendor import Vendor
    from app.models.vendor_relationship import VendorRelationship

    ids = [int(x.strip()) for x in tender_ids.split(",") if x.strip().isdigit()]
    ids = list(dict.fromkeys(ids))[:4]
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="Provide at least 2 valid tender IDs to compare.")

    tenders = db.query(Tender).filter(Tender.id.in_(ids)).all()
    if len(tenders) < 2:
        raise HTTPException(status_code=404, detail="At least two requested tenders were not found.")

    t_map = {t.id: t for t in tenders}
    ordered = [t_map[i] for i in ids if i in t_map]

    bids = db.query(Bid).filter(Bid.tender_id.in_([t.id for t in ordered])).all()
    v_ids = sorted({b.vendor_id for b in bids})
    v_map = {v.id: v for v in db.query(Vendor).filter(Vendor.id.in_(v_ids)).all()} if v_ids else {}

    bids_by_t: dict[int, list] = {}
    for b in bids:
        bids_by_t.setdefault(b.tender_id, []).append(b)

    # Overlapping vendors across compared tenders
    vendor_tender_sets: dict[int, set[int]] = {}
    for b in bids:
        vendor_tender_sets.setdefault(b.vendor_id, set()).add(b.tender_id)
    common_vendor_ids = [vid for vid, tset in vendor_tender_sets.items() if len(tset) >= 2]
    common_vendors = [
        {"vendor_id": vid, "name": v_map[vid].name if vid in v_map else f"Vendor #{vid}", "tenders_count": len(vendor_tender_sets[vid])}
        for vid in common_vendor_ids
    ]

    # Corporate links connecting any vendors appearing in the compared tenders
    rels = (
        db.query(VendorRelationship)
        .filter(
            VendorRelationship.vendor_a_id.in_(v_ids)
            & VendorRelationship.vendor_b_id.in_(v_ids)
        )
        .all()
        if len(v_ids) >= 2 else []
    )
    rel_list = [
        {
            "relationship_id": r.id,
            "vendor_a_id": r.vendor_a_id,
            "vendor_a_name": v_map[r.vendor_a_id].name if r.vendor_a_id in v_map else f"Vendor #{r.vendor_a_id}",
            "vendor_b_id": r.vendor_b_id,
            "vendor_b_name": v_map[r.vendor_b_id].name if r.vendor_b_id in v_map else f"Vendor #{r.vendor_b_id}",
            "relationship_type": r.relationship_type.value if hasattr(r.relationship_type, "value") else str(r.relationship_type),
            "confidence_score": r.confidence_score,
        }
        for r in rels
    ]

    # Pairwise TF-IDF document similarity across compared tenders
    docs = [
        {
            "id": t.id,
            "title": t.title,
            "department": t.department,
            "category": t.category.value if hasattr(t.category, "value") else str(t.category or "other"),
            "description": t.description,
            "extracted_text": t.extracted_text,
            "risk_score": t.risk_score,
        }
        for t in ordered
    ]
    sim_res = nlp_service.compute_document_similarity(
        target_id=ordered[0].id,
        documents=docs,
        limit=len(ordered),
        min_similarity=0.0,
    )
    doc_sim_map = {m["tender_id"]: m["cosine_similarity"] for m in sim_res.get("matches", [])}

    compared_rows = []
    winners_seen = []
    for t in ordered:
        tb = bids_by_t.get(t.id, [])
        win_b = next((b for b in tb if b.is_winner), None)
        win_name = v_map[win_b.vendor_id].name if (win_b and win_b.vendor_id in v_map) else None
        if win_name:
            winners_seen.append(win_name)
        est = float(t.estimated_value or 0.0)
        win_amt = float(win_b.bid_amount) if win_b else None
        price_dev_pct = round(((win_amt - est) / est) * 100.0, 2) if (est > 0 and win_amt is not None) else None
        rs = round(float(t.risk_score * 100.0 if (t.risk_score or 0) <= 1.0 else (t.risk_score or 0)), 1) if t.risk_score is not None else None
        compared_rows.append({
            "tender_id": t.id,
            "title": t.title,
            "department": t.department,
            "category": t.category.value if hasattr(t.category, "value") else str(t.category or "other"),
            "estimated_value": t.estimated_value,
            "currency": t.currency,
            "risk_score": rs,
            "bidder_count": len(tb),
            "winner_vendor_id": win_b.vendor_id if win_b else None,
            "winner_name": win_name,
            "winning_amount": win_amt,
            "price_deviation_pct": price_dev_pct,
            "similarity_to_primary": 1.0 if t.id == ordered[0].id else doc_sim_map.get(t.id, 0.0),
        })

    max_sim = max((m["cosine_similarity"] for m in sim_res.get("matches", [])), default=0.0)
    insights = []
    if max_sim >= 0.70:
        insights.append(f"High specification similarity detected (TF-IDF cosine {round(max_sim * 100, 1)}%).")
    if common_vendors:
        insights.append(f"{len(common_vendors)} vendor(s) bid across multiple compared tenders.")
    if len(set(winners_seen)) >= 2 and len(common_vendors) >= 2:
        insights.append("Overlapping bidders won different tenders — evaluate for potential rotational bid allocation.")
    if rel_list:
        insights.append(f"{len(rel_list)} observed corporate relationship(s) link participating vendors.")
    if not insights:
        insights.append("No elevated cross-tender specification overlap or shared relationship patterns observed.")

    return {
        "tenders": compared_rows,
        "common_vendors": common_vendors,
        "shared_relationships": rel_list,
        "max_document_similarity": round(max_sim, 4),
        "investigation_insight": " ".join(insights),
    }


@router.get("/{tender_id}/nlp", response_model=TenderNLPResponse)
def get_tender_nlp(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Return the stored NLP extraction result for a tender.

    If no result is stored yet (e.g. the tender was seeded without description
    text), triggers extraction on the fly and persists it before responding.
    """
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    # If result is missing, run extraction now (lazy populate)
    if not tender.nlp_result:
        _run_nlp(tender)
        if tender.nlp_result:
            db.commit()
            db.refresh(tender)

    if not tender.nlp_result:
        return TenderNLPResponse(
            tender_id  = tender_id,
            nlp_result = None,
            message    = "No description or extracted text available for NLP.",
        )

    return TenderNLPResponse(
        tender_id  = tender_id,
        nlp_result = NLPResult.from_json(tender.nlp_result),
        message    = "ok",
    )


@router.get("/{tender_id}", response_model=TenderRead)
def get_tender(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return tender


@router.post("", response_model=TenderRead, status_code=201)
def create_tender(
    payload: TenderCreate,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    tender = Tender(**payload.model_dump())
    db.add(tender)
    db.flush()          # get tender.id before NLP

    _run_nlp(tender)    # synchronous; fast enough for prototype (<200 ms)

    db.commit()
    db.refresh(tender)
    return tender


@router.get("/{tender_id}/document-similarity")
def get_tender_document_similarity(
    tender_id: int,
    limit: int = Query(5, ge=1, le=20),
    min_similarity: float = Query(0.10, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Compute TF-IDF + cosine similarity across tender titles, descriptions, and
    extracted PDF text via the consolidated NLP service.
    """
    target = db.query(Tender).filter(Tender.id == tender_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Tender not found")

    all_tenders = db.query(
        Tender.id,
        Tender.title,
        Tender.department,
        Tender.category,
        Tender.description,
        Tender.extracted_text,
        Tender.risk_score,
    ).all()

    documents = [
        {
            "id": t[0],
            "title": t[1],
            "department": t[2],
            "category": t[3].value if hasattr(t[3], "value") else str(t[3] or "other"),
            "description": t[4],
            "extracted_text": t[5],
            "risk_score": t[6],
        }
        for t in all_tenders
    ]
    return nlp_service.compute_document_similarity(
        target_id=tender_id,
        documents=documents,
        limit=limit,
        min_similarity=min_similarity,
    )


@router.patch("/{tender_id}", response_model=TenderRead)
def update_tender(
    tender_id: int,
    payload: TenderUpdate,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(tender, k, v)

    # Re-run NLP if description was updated
    if "description" in changes:
        _run_nlp(tender)

    db.commit()
    db.refresh(tender)
    return tender


@router.get("/{tender_id}/boq-analysis")
def get_tender_boq_analysis(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Item-level BOQ pricing investigation (Z-score, MAD, Cosine, Pearson, Isolation Forest, TF-IDF)."""
    from app.services.boq_analyzer import analyze_tender_boq

    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return analyze_tender_boq(tender_id, db)


@router.get("/{tender_id}/lifecycle")
def get_tender_lifecycle(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Return 5-stage Tender Lifecycle status and Cost Overrun metrics."""
    from app.models.bid import Bid
    from app.models.risk_assessment import RiskAssessment
    import json as _json

    t = db.query(Tender).filter(Tender.id == tender_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tender not found")

    bids = db.query(Bid).filter(Bid.tender_id == tender_id).all()
    win_bid = next((b for b in bids if b.is_winner), None)
    latest_ra = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.tender_id == tender_id)
        .order_by(RiskAssessment.id.desc())
        .first()
    )
    expl = _json.loads(latest_ra.explanation_json or "{}") if latest_ra else {}
    sub = expl.get("sub_scores", {}) or {}

    award_cost = float(t.award_amount) if t.award_amount else (float(win_bid.bid_amount) if win_bid else float(t.estimated_value or 0.0))
    final_cost = float(t.final_cost) if t.final_cost is not None else award_cost
    overrun_amt = round(final_cost - award_cost, 2) if (award_cost > 0 and t.final_cost is not None) else 0.0
    overrun_pct = round(((final_cost - award_cost) / award_cost) * 100.0, 2) if (award_cost > 0 and t.final_cost is not None) else 0.0

    days_window = (t.deadline - t.published_date).days if (t.deadline and t.published_date) else None
    short_bidding = days_window is not None and days_window < 14

    stages = [
        {
            "stage": "Tender publication",
            "status": "flagged" if short_bidding else ("complete" if t.published_date else "pending"),
            "detail": f"Bidding window: {days_window} days" if days_window is not None else "Publication/deadline dates recorded",
        },
        {
            "stage": "Bid submission",
            "status": "flagged" if ((sub.get("cover_bidding") or 0) >= 50 or (sub.get("vendor_relation") or 0) >= 50 or (sub.get("price_anomaly") or 0) >= 50) else ("complete" if bids else "pending"),
            "detail": f"{len(bids)} bid(s) evaluated",
        },
        {
            "stage": "Contract award",
            "status": "flagged" if ((sub.get("repeated_winner") or 0) >= 50 or (sub.get("bid_rotation") or 0) >= 50) else ("complete" if (t.status.value == "awarded" or win_bid) else "pending"),
            "detail": f"Award amount: {t.currency} {award_cost:,.2f}" if award_cost > 0 else "Pending award",
        },
        {
            "stage": "Contract execution",
            "status": "flagged" if (overrun_pct >= 15.0 or (t.amendment_count or 0) >= 2 or (t.delay_days or 0) >= 30) else ("in_progress" if (t.final_cost is not None or (t.amendment_count or 0) > 0) else "pending"),
            "detail": f"Amendments: {t.amendment_count or 0} · Delay: {t.delay_days or 0} days",
        },
        {
            "stage": "Completion and payment",
            "status": "complete" if (t.completion_status or "").lower() == "completed" else "pending",
            "detail": t.completion_status or ("Pending completion" if t.final_cost is None else f"Final cost: {t.currency} {final_cost:,.2f}"),
        },
    ]

    return {
        "tender_id": t.id,
        "currency": t.currency,
        "award_cost": round(award_cost, 2),
        "final_cost": round(final_cost, 2) if t.final_cost is not None else None,
        "cost_overrun_pct": overrun_pct,
        "additional_expenditure": overrun_amt,
        "amendment_count": t.amendment_count or 0,
        "delay_days": t.delay_days or 0,
        "completion_status": t.completion_status or "active",
        "stages": stages,
        "disclaimer": "Additional expenditure may have legitimate contractual explanations and requires investigation.",
    }


@router.get("/{tender_id}/evidence-timeline")
def get_tender_evidence_timeline(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Return chronological timeline of all events for investigation."""
    from app.models.bid import Bid
    from app.models.risk_assessment import RiskAssessment
    from app.models.note import Note
    from app.models.vendor_relationship import VendorRelationship
    from app.models.vendor import Vendor
    import json as _json

    t = db.query(Tender).filter(Tender.id == tender_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tender not found")

    events = []

    # 1. Tender publication
    if t.published_date:
        events.append({
            "id": f"pub_{t.id}",
            "timestamp": t.published_date.isoformat() if isinstance(t.published_date, datetime) else t.published_date,
            "type": "status_change",
            "actor": t.department or "System",
            "title": "Tender Published",
            "description": f"Procurement notice published: {t.title[:100]}",
            "metadata": {"status": "open", "category": t.category},
        })

    # 2. Bid submissions
    bids = db.query(Bid).filter(Bid.tender_id == tender_id).order_by(Bid.created_at).all()
    for bid in bids:
        vendor_name = bid.vendor_name or f"Vendor #{bid.vendor_id}"
        events.append({
            "id": f"bid_{bid.id}",
            "timestamp": bid.created_at.isoformat() if bid.created_at else t.published_date.isoformat() if t.published_date else datetime.utcnow().isoformat(),
            "type": "bid_submission",
            "actor": vendor_name,
            "title": f"{vendor_name} submitted bid",
            "description": f"Bid amount: {t.currency} {bid.bid_amount:,.2f}" + (f" (Winner ✓)" if bid.is_winner else ""),
            "metadata": {
                "bid_amount": float(bid.bid_amount),
                "is_winner": bid.is_winner,
                "currency": t.currency,
            },
            "severity": "high" if bid.is_winner else "low",
        })

    # 3. Risk assessments
    assessments = db.query(RiskAssessment).filter(RiskAssessment.tender_id == tender_id).order_by(RiskAssessment.created_at).all()
    for ra in assessments:
        risk_pct = (ra.risk_score or 0) * 100
        severity = "critical" if risk_pct >= 76 else "high" if risk_pct >= 51 else "medium" if risk_pct >= 26 else "low"
        events.append({
            "id": f"risk_{ra.id}",
            "timestamp": ra.created_at.isoformat() if ra.created_at else datetime.utcnow().isoformat(),
            "type": "risk_assessment",
            "actor": "TenderGuard AI",
            "title": f"Risk Assessment: {risk_pct:.1f}%",
            "description": f"Automated risk scoring completed. Composite score: {risk_pct:.1f}/100",
            "metadata": {
                "risk_score": round(risk_pct, 2),
                "risk_category": severity,
            },
            "severity": severity,
        })

    # 4. Status changes (awarding)
    if t.status.value == "awarded" and t.updated_at:
        win_bid = next((b for b in bids if b.is_winner), None)
        events.append({
            "id": f"award_{t.id}",
            "timestamp": t.updated_at.isoformat() if isinstance(t.updated_at, datetime) else t.updated_at,
            "type": "award",
            "actor": t.department or "Procurement Authority",
            "title": "Contract Awarded",
            "description": f"Contract awarded to {win_bid.vendor_name if win_bid else 'unknown vendor'}" + (f" for {t.currency} {t.award_amount:,.2f}" if t.award_amount else ""),
            "metadata": {
                "winner": win_bid.vendor_name if win_bid else "Unknown",
                "award_amount": float(t.award_amount) if t.award_amount else None,
            },
            "severity": "high",
        })

    # 5. Notes added
    notes = db.query(Note).filter(Note.tender_id == tender_id).order_by(Note.created_at).all()
    for note in notes:
        events.append({
            "id": f"note_{note.id}",
            "timestamp": note.created_at.isoformat() if note.created_at else datetime.utcnow().isoformat(),
            "type": "note_added",
            "actor": note.author or "Auditor",
            "title": "Investigation Note Added",
            "description": note.text[:150] + ("..." if len(note.text) > 150 else ""),
            "metadata": {"full_note": note.text},
        })

    # 6. Vendor relationships detected
    vendor_ids = [b.vendor_id for b in bids if b.vendor_id]
    if len(vendor_ids) >= 2:
        rels = db.query(VendorRelationship).filter(
            ((VendorRelationship.vendor_a_id.in_(vendor_ids)) & (VendorRelationship.vendor_b_id.in_(vendor_ids))) |
            ((VendorRelationship.vendor_b_id.in_(vendor_ids)) & (VendorRelationship.vendor_a_id.in_(vendor_ids)))
        ).all()
        
        for rel in rels:
            vendor_a = db.query(Vendor).filter(Vendor.id == rel.vendor_a_id).first()
            vendor_b = db.query(Vendor).filter(Vendor.id == rel.vendor_b_id).first()
            if vendor_a and vendor_b:
                rel_types = []
                if rel.shared_director: rel_types.append("director")
                if rel.shared_address: rel_types.append("address")
                if rel.shared_bank_account: rel_types.append("bank account")
                if rel.co_bid_history: rel_types.append("co-bidding")
                
                events.append({
                    "id": f"rel_{rel.id}",
                    "timestamp": rel.observation_date.isoformat() if rel.observation_date else t.published_date.isoformat() if t.published_date else datetime.utcnow().isoformat(),
                    "type": "relationship_detected",
                    "actor": "Graph Analysis Engine",
                    "title": f"Relationship Detected: {vendor_a.name} ↔ {vendor_b.name}",
                    "description": f"Shared {', '.join(rel_types)}. Confidence: {(rel.confidence or 0.0) * 100:.0f}%",
                    "metadata": {
                        "vendor_a": vendor_a.name,
                        "vendor_b": vendor_b.name,
                        "relationship_types": rel_types,
                        "confidence": round((rel.confidence or 0.0) * 100, 1),
                    },
                    "severity": "high" if (rel.confidence or 0) >= 0.75 else "medium",
                })

    # Sort all events chronologically (oldest first for display, then reverse for most recent first)
    events_sorted = sorted(events, key=lambda e: e["timestamp"], reverse=False)

    return {
        "tender_id": t.id,
        "total_events": len(events_sorted),
        "events": events_sorted,
    }


@router.patch("/{tender_id}/lifecycle")
def update_tender_lifecycle(
    tender_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    """Update post-award contract execution metrics (award_amount, final_cost, amendment_count, delay_days, completion_status)."""
    t = db.query(Tender).filter(Tender.id == tender_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tender not found")

    for field in ("award_amount", "final_cost", "amendment_count", "completion_status", "delay_days"):
        if field in payload:
            setattr(t, field, payload[field])
    db.commit()
    return get_tender_lifecycle(tender_id, db, current_user)


@router.post("/{tender_id}/assistant")
def query_investigation_assistant(
    tender_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Evidence-Grounded Investigation Assistant.
    Retrieves strictly from actual DB records (Bids, VendorRelationships, BoqItems,
    RiskAssessment detector outputs) using structured templates — zero hallucinated evidence.
    """
    import json as _json
    from app.models.bid import Bid
    from app.models.boq_item import BoqItem
    from app.models.risk_assessment import RiskAssessment
    from app.models.vendor import Vendor
    from app.models.vendor_relationship import VendorRelationship
    from app.services.boq_analyzer import analyze_tender_boq

    question = str(payload.get("question") or "Why was this tender flagged?").strip()
    t = db.query(Tender).filter(Tender.id == tender_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tender not found")

    bids = db.query(Bid).filter(Bid.tender_id == tender_id).all()
    v_ids = sorted({b.vendor_id for b in bids})
    v_map = {v.id: v for v in db.query(Vendor).filter(Vendor.id.in_(v_ids)).all()} if v_ids else {}
    rels = (
        db.query(VendorRelationship)
        .filter(VendorRelationship.vendor_a_id.in_(v_ids) & VendorRelationship.vendor_b_id.in_(v_ids))
        .all()
        if len(v_ids) >= 2 else []
    )
    boq_count = db.query(BoqItem).filter(BoqItem.tender_id == tender_id).count()
    ra = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.tender_id == tender_id)
        .order_by(RiskAssessment.id.desc())
        .first()
    )
    expl = _json.loads(ra.explanation_json or "{}") if ra else {}
    sub_scores = expl.get("sub_scores", {}) or {}
    alerts = expl.get("investigation_alerts", []) or []
    completeness = expl.get("data_completeness", {}) or {}

    indicators: list[dict] = []
    if rels:
        rel_desc = ", ".join(
            f"{v_map[r.vendor_a_id].name if r.vendor_a_id in v_map else r.vendor_a_id} ↔ "
            f"{v_map[r.vendor_b_id].name if r.vendor_b_id in v_map else r.vendor_b_id} "
            f"({r.relationship_type.value if hasattr(r.relationship_type, 'value') else r.relationship_type}, conf={r.confidence_score:.2f})"
            for r in rels[:4]
        )
        indicators.append({"indicator": "Vendor relationship", "score": sub_scores.get("vendor_relation"), "evidence": rel_desc})

    for key, label in (
        ("cover_bidding", "Cover bidding"),
        ("complementary_bidding", "Complementary bidding"),
        ("price_anomaly", "Price anomaly"),
        ("repeated_winner", "Repeated winner"),
        ("bid_rotation", "Bid rotation"),
        ("collusion_emergence", "Historical co-bidding emergence"),
    ):
        val = sub_scores.get(key)
        if val is not None and float(val) >= 45.0:
            indicators.append({
                "indicator": label,
                "score": val,
                "evidence": f"Verified detector score {float(val):.1f}/100 for {label.lower()}.",
            })

    q_lower = question.lower()
    if "boq" in q_lower or "item" in q_lower:
        if boq_count == 0:
            answer = f"No BOQ item records are uploaded for Tender #{t.id} ('{t.title}'). Upload a boq_items CSV/Excel to run item-level Z-score, MAD, and Isolation Forest checks."
        else:
            boq_res = analyze_tender_boq(tender_id, db)
            answer = (
                f"BOQ analysis for Tender #{t.id} examined {boq_res['item_count']} item group(s) across {boq_res['vendor_count']} vendor(s). "
                + (" ".join(boq_res["findings"]) if boq_res["findings"] else "No item unit prices exceeded outlier thresholds.")
            )
    elif "limitation" in q_lower or "missing" in q_lower or "data" in q_lower:
        missing = completeness.get("missing_items", [])
        unavail = [k for k, v in (expl.get("detector_availability") or {}).items() if not v.get("available")]
        answer = (
            f"Data completeness for Tender #{t.id} is {completeness.get('completeness_pct', 'unknown')}% with {len(bids)} bid(s). "
            + (f"Missing items: {'; '.join(missing)}. " if missing else "All core bid fields present. ")
            + (f"Unavailable detectors due to missing inputs: {', '.join(unavail)}." if unavail else "All 7 detectors had required inputs.")
        )
    elif "action" in q_lower or "recommend" in q_lower or "next" in q_lower:
        actions = [a.get("recommended_action") for a in alerts if a.get("recommended_action")]
        if actions:
            answer = "Recommended audit verification steps grounded in triggered alerts: " + " | ".join(actions)
        else:
            answer = "No high-severity alerts require immediate escalation; retain standard procurement documentation."
    else:
        risk_cat = expl.get("risk_category", ra.risk_category.value if (ra and hasattr(ra.risk_category, "value")) else "unscored")
        if completeness.get("insufficient_data"):
            answer = (
                f"Tender #{t.id} ('{t.title}') is classified as INSUFFICIENT DATA (not low risk) because "
                + "; ".join(completeness.get("missing_items", ["required inputs are missing"])) + "."
            )
        elif indicators:
            lines = [f"{idx + 1}. {ind['indicator']}: {ind['evidence']}" for idx, ind in enumerate(indicators)]
            answer = (
                f"Tender #{t.id} ('{t.title}') is rated {str(risk_cat).upper()} risk "
                f"(Hybrid Score: {expl.get('composite_score', 'N/A')}/100, ML Base: {expl.get('ml_model_score', 'N/A')}/100) "
                f"based on {len(indicators)} verified indicator(s): " + " ".join(lines)
            )
        else:
            answer = (
                f"Tender #{t.id} ('{t.title}') currently shows {str(risk_cat).upper()} risk "
                f"(Score: {expl.get('composite_score', 'N/A')}/100) across {len(bids)} bid(s) with no active collusion alerts."
            )

    return {
        "tender_id": t.id,
        "question": question,
        "answer": answer,
        "detected_indicators": indicators,
        "supporting_records": {
            "tender_id": t.id,
            "bid_ids": [b.id for b in bids],
            "vendor_ids": v_ids,
            "relationship_ids": [r.id for r in rels],
            "boq_items_count": boq_count,
            "assessment_id": ra.id if ra else None,
        },
        "grounding_guarantee": "grounded_in_db_and_verified_detectors_only",
        "disclaimer": "Generated strictly from stored database records and detector outputs as an investigative aid, not proof of wrongdoing.",
    }
