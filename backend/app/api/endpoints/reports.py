"""
Forensic PDF Report Generation Endpoints.
Authenticated users can generate and download tamper-evident PDF dossiers;
investigator identity is derived from the verified JWT token.
"""
from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.models.audit_log import AuditLogBlock
from app.models.bid import Bid
from app.models.boq_item import BoqItem
from app.models.risk_assessment import RiskAssessment
from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.vendor_relationship import VendorRelationship
from app.services import reports as reports_svc

router = APIRouter()


@router.get("/comparative")
def get_comparative_investigation_report(
    tender_ids: str = Query(..., description="Comma-separated tender IDs (2-6)"),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Generate a Comparative Investigation Report across 2–6 selected tenders
    with explicit database source references (assessment, bid, relationship,
    BOQ, and SHA-256 audit ledger block references).
    """
    try:
        ids = [int(x.strip()) for x in tender_ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(status_code=422, detail="tender_ids must be comma-separated integers.")

    ids = list(dict.fromkeys(ids))
    if len(ids) < 2 or len(ids) > 6:
        raise HTTPException(status_code=422, detail="Provide between 2 and 6 distinct tender IDs.")

    tenders = db.query(Tender).filter(Tender.id.in_(ids)).all()
    by_id = {t.id: t for t in tenders}
    missing = [tid for tid in ids if tid not in by_id]
    if missing:
        raise HTTPException(status_code=404, detail=f"Tenders not found: {missing}")

    items = []
    vendor_sets: list[set[str]] = []

    for tid in ids:
        t = by_id[tid]
        ra = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.tender_id == tid)
            .order_by(RiskAssessment.id.desc())
            .first()
        )
        bids = db.query(Bid).filter(Bid.tender_id == tid).all()
        bid_ids = [b.id for b in bids]
        v_ids = sorted({b.vendor_id for b in bids})
        v_rows = db.query(Vendor).filter(Vendor.id.in_(v_ids)).all() if v_ids else []
        v_names = {v.id: v.name for v in v_rows}
        vendor_sets.append({v.name for v in v_rows})

        winner_bid = next((b for b in bids if b.is_winner), None)
        rels = (
            db.query(VendorRelationship)
            .filter(
                VendorRelationship.vendor_a_id.in_(v_ids),
                VendorRelationship.vendor_b_id.in_(v_ids),
            )
            .all()
            if len(v_ids) >= 2
            else []
        )
        boq_rows = db.query(BoqItem.id).filter(BoqItem.tender_id == tid).all()
        audit_rows = (
            db.query(AuditLogBlock.id, AuditLogBlock.current_hash, AuditLogBlock.action)
            .filter(AuditLogBlock.entity_type == "tender", AuditLogBlock.entity_id == tid)
            .order_by(AuditLogBlock.id.desc())
            .limit(5)
            .all()
        )

        score_100 = (
            round(float(t.risk_score * 100.0 if t.risk_score <= 1.0 else t.risk_score), 1)
            if t.risk_score is not None
            else None
        )
        flags: list[str] = []
        if t.anomaly_flags:
            try:
                flags = json.loads(t.anomaly_flags)
            except Exception:
                flags = []

        overrun_pct: Optional[float] = None
        if t.award_amount and t.final_cost and t.award_amount > 0:
            overrun_pct = round(((t.final_cost - t.award_amount) / t.award_amount) * 100.0, 2)

        items.append({
            "tender_id": t.id,
            "reference_number": f"TND-{t.id:05d}",
            "title": t.title,
            "department": t.department or "Unspecified",
            "category": t.category.value if hasattr(t.category, "value") else (t.category or "other"),
            "status": t.status.value if hasattr(t.status, "value") else str(t.status),
            "estimated_value": t.estimated_value,
            "currency": t.currency or "USD",
            "risk_score": score_100,
            "risk_category": (ra.risk_category.value if hasattr(ra.risk_category, "value") else str(ra.risk_category)) if ra else "unscored",
            "bid_count": len(bids),
            "winner_name": v_names.get(winner_bid.vendor_id) if winner_bid else None,
            "winning_amount": winner_bid.bid_amount if winner_bid else None,
            "flagged_factors": flags,
            "cost_overrun_pct": overrun_pct,
            "source_references": {
                "tender_record": f"tenders.id={t.id}",
                "assessment_id": ra.id if ra else None,
                "bid_ids": bid_ids,
                "vendor_ids": v_ids,
                "relationship_ids": [r.id for r in rels],
                "boq_item_ids": [r[0] for r in boq_rows],
                "source_document_url": t.source_document_url,
                "audit_blocks": [
                    {"block_id": b[0], "hash_prefix": b[1][:16], "action": b[2]}
                    for b in audit_rows
                ],
            },
        })

    overlapping_vendors = sorted(set.intersection(*vendor_sets)) if vendor_sets else []
    total_flagged_val = sum(
        float(it["estimated_value"] or 0.0)
        for it in items
        if (it["risk_score"] or 0.0) >= 51.0
    )

    return {
        "generated_for": f"{current_user.name} ({current_user.sub})",
        "tender_count": len(items),
        "overlapping_vendors": overlapping_vendors,
        "combined_flagged_value_triage": round(total_flagged_val, 2),
        "tenders": items,
        "disclaimer": (
            "Comparative investigative report generated from persisted database assessments "
            "and cryptographic audit logs. Risk flags are investigative signals, not conclusive legal proof."
        ),
    }


@router.get("/tender/{tender_id}/pdf")
def download_tender_pdf_report(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Generate and stream a statutory PDF audit dossier."""
    try:
        actor_label = f"{current_user.name} ({current_user.sub})"
        pdf_bytes = reports_svc.generate_tender_pdf_report(
            tender_id=tender_id, db=db, investigator=actor_label
        )
        filename = f"TenderGuard_Audit_Dossier_TND_{tender_id:05d}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "X-Audit-Dossier-Tender-ID": str(tender_id),
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate audit report: {e}")
