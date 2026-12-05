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
