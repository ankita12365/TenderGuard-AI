"""
Vendor endpoints — read + review-status write.

GET  /api/v1/vendors                    list vendors (paginated)
GET  /api/v1/vendors/{id}               single vendor detail
GET  /api/v1/vendors/{id}/relationships vendor relationship edges
GET  /api/v1/vendors/{id}/bids          bids placed by this vendor (with tender info)
"""
from __future__ import annotations
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.vendor import Vendor
from app.models.vendor_relationship import VendorRelationship
from app.models.bid import Bid
from app.models.tender import Tender
from app.models.risk_assessment import RiskAssessment

logger = logging.getLogger(__name__)
router = APIRouter()


class VendorSummary(BaseModel):
    id: int; name: str; registration_number: str
    address: Optional[str]; incorporation_date: Optional[str]
    directors: list[str]; contact_email: Optional[str]
    total_bids: int; wins: int; win_rate: float
    model_config = {"from_attributes": True}


class RelationshipOut(BaseModel):
    id: int; vendor_a_id: int; vendor_b_id: int
    relationship_type: str; confidence_score: float
    first_observed: Optional[str]; last_observed: Optional[str]
    other_vendor_name: Optional[str]


class VendorBidOut(BaseModel):
    bid_id: int
    tender_id: int
    tender_title: str
    tender_category: Optional[str] = None
    tender_department: Optional[str] = None
    bid_amount: float
    is_winner: bool
    submission_date: Optional[str]
    risk_score: Optional[float]
    risk_category: Optional[str]


@router.get("", response_model=list[VendorSummary])
def list_vendors(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    vendors = db.query(Vendor).offset(skip).limit(limit).all()
    out = []
    for v in vendors:
        bids = db.query(Bid).filter(Bid.vendor_id == v.id).all()
        wins = sum(1 for b in bids if b.is_winner)
        dirs: list[str] = []
        if v.directors:
            try: dirs = json.loads(v.directors)
            except Exception: dirs = [v.directors]
        out.append(VendorSummary(
            id=v.id, name=v.name, registration_number=v.registration_number,
            address=v.address,
            incorporation_date=v.incorporation_date.isoformat() if v.incorporation_date else None,
            directors=dirs, contact_email=v.contact_email,
            total_bids=len(bids), wins=wins,
            win_rate=round(wins / len(bids), 4) if bids else 0.0,
        ))
    return out


@router.get("/{vendor_id}", response_model=VendorSummary)
def get_vendor(vendor_id: int, db: Session = Depends(get_db)):
    v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    if not v:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")
    bids = db.query(Bid).filter(Bid.vendor_id == vendor_id).all()
    wins = sum(1 for b in bids if b.is_winner)
    dirs: list[str] = []
    if v.directors:
        try: dirs = json.loads(v.directors)
        except Exception: dirs = [v.directors]
    return VendorSummary(
        id=v.id, name=v.name, registration_number=v.registration_number,
        address=v.address,
        incorporation_date=v.incorporation_date.isoformat() if v.incorporation_date else None,
        directors=dirs, contact_email=v.contact_email,
        total_bids=len(bids), wins=wins,
        win_rate=round(wins / len(bids), 4) if bids else 0.0,
    )


@router.get("/{vendor_id}/relationships", response_model=list[RelationshipOut])
def get_vendor_relationships(vendor_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(VendorRelationship)
        .filter(
            (VendorRelationship.vendor_a_id == vendor_id) |
            (VendorRelationship.vendor_b_id == vendor_id)
        )
        .all()
    )
    out = []
    for r in rows:
        other_id = r.vendor_b_id if r.vendor_a_id == vendor_id else r.vendor_a_id
        other = db.query(Vendor.name).filter(Vendor.id == other_id).first()
        rtype = r.relationship_type.value if hasattr(r.relationship_type, "value") else str(r.relationship_type)
        out.append(RelationshipOut(
            id=r.id, vendor_a_id=r.vendor_a_id, vendor_b_id=r.vendor_b_id,
            relationship_type=rtype, confidence_score=r.confidence_score,
            first_observed=r.first_observed.isoformat() if r.first_observed else None,
            last_observed=r.last_observed.isoformat() if r.last_observed else None,
            other_vendor_name=other[0] if other else None,
        ))
    return out


@router.get("/{vendor_id}/bids", response_model=list[VendorBidOut])
def get_vendor_bids(
    vendor_id: int,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Bid, Tender)
        .join(Tender, Tender.id == Bid.tender_id)
        .filter(Bid.vendor_id == vendor_id)
        .order_by(Bid.id.desc())
        .limit(limit)
        .all()
    )
    out = []
    for (bid, tender) in rows:
        ra = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.tender_id == tender.id)
            .order_by(RiskAssessment.id.desc()).first()
        )
        rcat = None
        if ra:
            rcat = ra.risk_category.value if hasattr(ra.risk_category, "value") else str(ra.risk_category)
        tcat = tender.category.value if hasattr(tender.category, "value") else str(tender.category) if tender.category else None
        out.append(VendorBidOut(
            bid_id=bid.id,
            tender_id=tender.id,
            tender_title=tender.title,
            tender_category=tcat,
            tender_department=tender.department,
            bid_amount=bid.bid_amount,
            is_winner=bid.is_winner,
            submission_date=bid.submission_date.isoformat() if bid.submission_date else None,
            risk_score=ra.risk_score if ra else None,
            risk_category=rcat,
        ))
    return out
