"""
Review & notes endpoints for auditors.

PATCH /api/v1/tenders/{id}/review      update review_status
PATCH /api/v1/tenders/{id}/notes       append or replace case notes
GET   /api/v1/tenders/{id}/notes       fetch notes for a tender
GET   /api/v1/review/queue             tenders sorted by risk, with review status
GET   /api/v1/activity                 activity log (paginated, newest first)
POST  /api/v1/activity                 append an activity log entry
"""
from __future__ import annotations
import json
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.tender import Tender
from app.models.risk_assessment import RiskAssessment
from app.models.activity_log import ActivityLog

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────

class ReviewUpdate(BaseModel):
    review_status: str          # "pending" | "reviewed" | "escalated"
    reviewed_by:   Optional[str] = "auditor"


class NoteEntry(BaseModel):
    text:       str
    author:     str = "auditor"
    created_at: Optional[str] = None


class NotesUpdate(BaseModel):
    note: str
    author: str = "auditor"


class ReviewQueueItem(BaseModel):
    tender_id:     int
    title:         str
    department:    Optional[str]
    risk_score:    float
    risk_category: str
    review_status: str
    assessment_id: int
    generated_at:  str
    days_ago:      int
    flagged_factors: list[str]


class ActivityOut(BaseModel):
    id:         int
    actor:      str
    action:     str
    category:   Optional[str]
    detail:     Optional[dict]
    created_at: str


class ActivityCreate(BaseModel):
    actor:    str = "system"
    action:   str
    category: Optional[str] = None
    detail:   Optional[dict] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _latest_ra(tender_id: int, db: Session) -> Optional[RiskAssessment]:
    return (
        db.query(RiskAssessment)
        .filter(RiskAssessment.tender_id == tender_id)
        .order_by(RiskAssessment.id.desc())
        .first()
    )


# ── Review status ─────────────────────────────────────────────────────────────

@router.patch("/tenders/{tender_id}/review")
def update_review_status(
    tender_id: int,
    payload: ReviewUpdate,
    db: Session = Depends(get_db),
):
    ra = _latest_ra(tender_id, db)
    if not ra:
        raise HTTPException(404, f"No assessment for tender {tender_id}")
    valid = {"pending", "reviewed", "escalated"}
    if payload.review_status not in valid:
        raise HTTPException(422, f"review_status must be one of {valid}")
    ra.review_status = payload.review_status
    ra.reviewed_by   = payload.reviewed_by
    if payload.review_status in ("reviewed", "escalated"):
        ra.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    # Log
    db.add(ActivityLog(
        actor=payload.reviewed_by or "auditor",
        action="review_status_change",
        category="review",
        detail=json.dumps({"tender_id": tender_id, "status": payload.review_status}),
    ))
    db.commit()
    return {"tender_id": tender_id, "review_status": ra.review_status}


# ── Notes ─────────────────────────────────────────────────────────────────────

@router.get("/tenders/{tender_id}/notes", response_model=list[NoteEntry])
def get_notes(tender_id: int, db: Session = Depends(get_db)):
    ra = _latest_ra(tender_id, db)
    if not ra:
        return []
    if not ra.notes:
        return []
    try:
        return [NoteEntry(**n) for n in json.loads(ra.notes)]
    except Exception:
        return []


@router.patch("/tenders/{tender_id}/notes")
def append_note(
    tender_id: int,
    payload: NotesUpdate,
    db: Session = Depends(get_db),
):
    ra = _latest_ra(tender_id, db)
    if not ra:
        raise HTTPException(404, f"No assessment for tender {tender_id}")
    existing: list[dict] = []
    if ra.notes:
        try: existing = json.loads(ra.notes)
        except Exception: existing = []
    existing.append({
        "text":       payload.note,
        "author":     payload.author,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    ra.notes = json.dumps(existing)
    db.commit()
    return {"tender_id": tender_id, "note_count": len(existing)}


# ── Review queue ──────────────────────────────────────────────────────────────

@router.get("/review/queue", response_model=list[ReviewQueueItem])
def get_review_queue(
    status: Optional[str] = Query(None, description="pending|reviewed|escalated"),
    limit:  int = Query(50, ge=1, le=200),
    db:     Session = Depends(get_db),
):
    """
    Tenders sorted by risk score descending, with their review status.
    Defaults to showing pending + escalated items first.
    """
    now = datetime.now(timezone.utc)

    # Get latest RA per tender using a subquery
    from sqlalchemy import func
    subq = (
        db.query(
            RiskAssessment.tender_id,
            func.max(RiskAssessment.id).label("max_id"),
        )
        .group_by(RiskAssessment.tender_id)
        .subquery()
    )

    q = (
        db.query(Tender, RiskAssessment)
        .join(subq, subq.c.tender_id == Tender.id)
        .join(RiskAssessment, RiskAssessment.id == subq.c.max_id)
        .filter(RiskAssessment.risk_score.isnot(None))
    )
    if status:
        q = q.filter(RiskAssessment.review_status == status)

    rows = q.order_by(RiskAssessment.risk_score.desc()).limit(limit).all()

    out: list[ReviewQueueItem] = []
    for (tender, ra) in rows:
        rcat = ra.risk_category.value if hasattr(ra.risk_category, "value") else str(ra.risk_category)
        rstatus = ra.review_status or "pending"
        flagged: list[str] = []
        if ra.explanation_json:
            try:
                expl = json.loads(ra.explanation_json)
                subs = expl.get("sub_scores", {})
                flagged = [k for k, v in subs.items() if v >= 50]
            except Exception:
                pass
        gen_at = ra.generated_at or now
        days_ago = max(0, (now.replace(tzinfo=None) - gen_at.replace(tzinfo=None)).days)
        out.append(ReviewQueueItem(
            tender_id     = tender.id,
            title         = tender.title,
            department    = tender.department,
            risk_score    = ra.risk_score,
            risk_category = rcat,
            review_status = rstatus,
            assessment_id = ra.id,
            generated_at  = gen_at.isoformat(),
            days_ago      = days_ago,
            flagged_factors = flagged,
        ))
    return out


# ── Activity log ──────────────────────────────────────────────────────────────

@router.get("/activity", response_model=list[ActivityOut])
def list_activity(
    category: Optional[str] = Query(None),
    limit:    int = Query(50, ge=1, le=200),
    db:       Session = Depends(get_db),
):
    q = db.query(ActivityLog)
    if category:
        q = q.filter(ActivityLog.category == category)
    rows = q.order_by(ActivityLog.id.desc()).limit(limit).all()
    out = []
    for r in rows:
        detail = None
        if r.detail:
            try: detail = json.loads(r.detail)
            except Exception: detail = {"raw": r.detail}
        out.append(ActivityOut(
            id=r.id, actor=r.actor, action=r.action,
            category=r.category, detail=detail,
            created_at=r.created_at.isoformat() if r.created_at else "",
        ))
    return out


@router.post("/activity", response_model=ActivityOut, status_code=201)
def create_activity(payload: ActivityCreate, db: Session = Depends(get_db)):
    entry = ActivityLog(
        actor=payload.actor, action=payload.action,
        category=payload.category,
        detail=json.dumps(payload.detail) if payload.detail else None,
    )
    db.add(entry); db.commit(); db.refresh(entry)
    detail = None
    if entry.detail:
        try: detail = json.loads(entry.detail)
        except Exception: pass
    return ActivityOut(
        id=entry.id, actor=entry.actor, action=entry.action,
        category=entry.category, detail=detail,
        created_at=entry.created_at.isoformat(),
    )
