"""
Vendor endpoints — authenticated access with relationship counts and risk tiers.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.models.bid import Bid
from app.models.risk_assessment import RiskAssessment
from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.vendor_relationship import VendorRelationship

logger = logging.getLogger(__name__)
router = APIRouter()


class VendorSummary(BaseModel):
    id: int
    name: str
    registration_number: str
    address: Optional[str]
    incorporation_date: Optional[str]
    directors: list[str]
    contact_email: Optional[str]
    total_bids: int
    wins: int
    win_rate: float
    flagged_ties_count: int = 0
    risk_category: str = "low"
    max_risk_score: float = 0.0
    risk_rank: Optional[int] = None
    ownership_verified: bool = False
    ownership_status: str = "unverified"
    total_awarded_value: float = 0.0
    department_concentration: dict = {}
    model_config = {"from_attributes": True}


class RelationshipOut(BaseModel):
    id: int
    vendor_a_id: int
    vendor_b_id: int
    relationship_type: str
    confidence_score: float
    first_observed: Optional[str]
    last_observed: Optional[str]
    other_vendor_name: Optional[str]
    evidence_source: str = "observed"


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


def _risk_cat_from_100(score: float) -> str:
    if score >= 76:
        return "critical"
    if score >= 51:
        return "high"
    if score >= 26:
        return "medium"
    return "low"


def _build_vendor_summary(v: Vendor, db: Session) -> VendorSummary:
    bids = db.query(Bid).filter(Bid.vendor_id == v.id).all()
    wins = sum(1 for b in bids if b.is_winner)
    ties = (
        db.query(VendorRelationship)
        .filter((VendorRelationship.vendor_a_id == v.id) | (VendorRelationship.vendor_b_id == v.id))
        .count()
    )
    tender_ids = [b.tender_id for b in bids]
    max_risk = 0.0
    dept_bids_map: dict[str, int] = {}
    dept_wins_map: dict[str, int] = {}
    total_awarded_val = 0.0
    if tender_ids:
        t_rows = db.query(Tender.id, Tender.risk_score, Tender.department).filter(Tender.id.in_(tender_ids)).all()
        dept_by_tid = {r[0]: (r[2] or "Unspecified") for r in t_rows}
        t_scores = [r[1] for r in t_rows if r[1] is not None]
        if t_scores:
            max_risk = max((s * 100.0 if s <= 1.0 else s) for s in t_scores)
        for b in bids:
            d = dept_by_tid.get(b.tender_id, "Unspecified")
            dept_bids_map[d] = dept_bids_map.get(d, 0) + 1
            if b.is_winner:
                dept_wins_map[d] = dept_wins_map.get(d, 0) + 1
                total_awarded_val += float(b.bid_amount or 0.0)
    if ties > 0 and max_risk < 51:
        max_risk = max(max_risk, min(100.0, 35.0 + ties * 18.0))

    total_b = len(bids)
    dept_hhi = (
        round(sum((cnt / total_b) ** 2 for cnt in dept_bids_map.values()), 4)
        if total_b > 0 else 0.0
    )
    dept_breakdown = [
        {
            "department": d,
            "bids": cnt,
            "wins": dept_wins_map.get(d, 0),
            "share_pct": round((cnt / total_b) * 100.0, 1) if total_b > 0 else 0.0,
        }
        for d, cnt in sorted(dept_bids_map.items(), key=lambda item: -item[1])
    ]
    top_dept = dept_breakdown[0] if dept_breakdown else None

    dirs: list[str] = []
    if v.directors:
        try:
            dirs = json.loads(v.directors)
        except Exception:
            dirs = [v.directors]

    ownership_verified = bool(dirs or (v.address and v.address.strip()))
    ownership_status = (
        "verified_connected"
        if ties > 0
        else ("verified_independent" if ownership_verified else "unverified")
    )

    return VendorSummary(
        id=v.id,
        name=v.name,
        registration_number=v.registration_number,
        address=v.address,
        incorporation_date=v.incorporation_date.isoformat() if v.incorporation_date else None,
        directors=dirs,
        contact_email=v.contact_email,
        total_bids=len(bids),
        wins=wins,
        win_rate=round(wins / len(bids), 4) if bids else 0.0,
        flagged_ties_count=ties,
        risk_category=_risk_cat_from_100(max_risk),
        max_risk_score=round(max_risk, 1),
        ownership_verified=ownership_verified,
        ownership_status=ownership_status,
        total_awarded_value=round(total_awarded_val, 2),
        department_concentration={
            "hhi": dept_hhi,
            "top_department": top_dept["department"] if top_dept else None,
            "top_department_share_pct": top_dept["share_pct"] if top_dept else 0.0,
            "departments": dept_breakdown[:10],
        },
    )


@router.get("", response_model=list[VendorSummary])
def list_vendors(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    vendors = db.query(Vendor).order_by(Vendor.id.asc()).offset(skip).limit(limit).all()
    summaries = [_build_vendor_summary(v, db) for v in vendors]
    ranked = sorted(
        summaries,
        key=lambda x: (-x.max_risk_score, -x.flagged_ties_count, -x.win_rate, x.id),
    )
    for idx, item in enumerate(ranked, start=1):
        item.risk_rank = idx
    return summaries


@router.get("/{vendor_id}", response_model=VendorSummary)
def get_vendor(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    if not v:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")
    return _build_vendor_summary(v, db)


@router.get("/{vendor_id}/relationships", response_model=list[RelationshipOut])
def get_vendor_relationships(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    rows = (
        db.query(VendorRelationship)
        .filter(
            (VendorRelationship.vendor_a_id == vendor_id)
            | (VendorRelationship.vendor_b_id == vendor_id)
        )
        .all()
    )
    out = []
    for r in rows:
        other_id = r.vendor_b_id if r.vendor_a_id == vendor_id else r.vendor_a_id
        other = db.query(Vendor.name).filter(Vendor.id == other_id).first()
        rtype = r.relationship_type.value if hasattr(r.relationship_type, "value") else str(r.relationship_type)
        out.append(RelationshipOut(
            id=r.id,
            vendor_a_id=r.vendor_a_id,
            vendor_b_id=r.vendor_b_id,
            relationship_type=rtype,
            confidence_score=r.confidence_score,
            first_observed=r.first_observed.isoformat() if r.first_observed else None,
            last_observed=r.last_observed.isoformat() if r.last_observed else None,
            other_vendor_name=other[0] if other else None,
            evidence_source="observed",
        ))
    return out


@router.get("/{vendor_id}/bids", response_model=list[VendorBidOut])
def get_vendor_bids(
    vendor_id: int,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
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
            .order_by(RiskAssessment.id.desc())
            .first()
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



class TenderSimilarityOut(BaseModel):
    """Tender document similarity result"""
    tender_id: int
    tender_title: str
    department: Optional[str]
    category: Optional[str]
    similarity_score: float
    is_duplicate_suspect: bool
    common_terms: list[str] = []


@router.get("/{vendor_id}/tender-similarity", response_model=list[TenderSimilarityOut])
def get_tender_similarity(
    vendor_id: int,
    min_similarity: float = Query(0.6, ge=0.0, le=1.0, description="Minimum cosine similarity threshold"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Analyze tender document similarity using TF-IDF and cosine similarity.
    Returns tenders bid on by this vendor that are suspiciously similar to each other,
    indicating potential duplicate submissions or coordinated bidding patterns.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np

    # Get all tenders this vendor bid on
    rows = (
        db.query(Bid, Tender)
        .join(Tender, Tender.id == Bid.tender_id)
        .filter(Bid.vendor_id == vendor_id)
        .order_by(Bid.id.desc())
        .all()
    )

    if len(rows) < 2:
        return []  # Need at least 2 tenders to compare

    # Extract tender documents (title + description if available)
    tender_docs = []
    tender_meta = []
    for (bid, tender) in rows:
        # Combine title and description for better similarity matching
        doc = tender.title or ""
        if hasattr(tender, 'description') and tender.description:
            doc += " " + tender.description
        
        tender_docs.append(doc)
        tcat = tender.category.value if hasattr(tender.category, "value") else str(tender.category) if tender.category else None
        tender_meta.append({
            "tender_id": tender.id,
            "tender_title": tender.title,
            "department": tender.department,
            "category": tcat,
        })

    # Compute TF-IDF vectors
    try:
        vectorizer = TfidfVectorizer(
            max_features=500,
            stop_words='english',
            ngram_range=(1, 2),  # Include unigrams and bigrams
            min_df=1,
            max_df=0.95
        )
        tfidf_matrix = vectorizer.fit_transform(tender_docs)
        
        # Compute pairwise cosine similarity
        cosine_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)
        
        # Find similar pairs (excluding self-similarity)
        similar_pairs = []
        for i in range(len(tender_docs)):
            for j in range(i + 1, len(tender_docs)):
                similarity = cosine_sim[i][j]
                if similarity >= min_similarity:
                    # Get common important terms
                    tfidf_i = tfidf_matrix[i].toarray()[0]
                    tfidf_j = tfidf_matrix[j].toarray()[0]
                    feature_names = vectorizer.get_feature_names_out()
                    
                    # Find terms that are important in both documents
                    common_scores = np.minimum(tfidf_i, tfidf_j)
                    top_indices = np.argsort(common_scores)[-5:][::-1]  # Top 5 common terms
                    common_terms = [feature_names[idx] for idx in top_indices if common_scores[idx] > 0.1]
                    
                    similar_pairs.append({
                        "tender_id": tender_meta[j]["tender_id"],
                        "tender_title": tender_meta[j]["tender_title"],
                        "department": tender_meta[j]["department"],
                        "category": tender_meta[j]["category"],
                        "similarity_score": round(float(similarity), 3),
                        "is_duplicate_suspect": similarity >= 0.85,  # Very high similarity threshold
                        "common_terms": common_terms
                    })
        
        # Sort by similarity score descending and limit results
        similar_pairs.sort(key=lambda x: x["similarity_score"], reverse=True)
        return similar_pairs[:limit]
        
    except Exception as e:
        logger.error(f"TF-IDF similarity computation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to compute tender similarity: {str(e)}"
        )
