"""
Investigation & Case Review Workflow Endpoints — TenderGuard AI.

Supports:
  PATCH /api/v1/tenders/{id}/review      update investigation status, priority, assignee, evidence, rationale & history
  PATCH /api/v1/tenders/{id}/notes       append structured case note
  GET   /api/v1/tenders/{id}/notes       fetch case notes
  GET   /api/v1/review/queue             prioritized investigation queue
  GET   /api/v1/activity                 activity log
  POST  /api/v1/activity                 append activity log entry
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.models.activity_log import ActivityLog
from app.models.risk_assessment import RiskAssessment
from app.models.tender import Tender
from app.services.audit import record_event

logger = logging.getLogger(__name__)
router = APIRouter()

VALID_REVIEW_STATUSES = {
    "pending",
    "reviewed",
    "escalated",
    "FLAGGED_FOR_AUDIT",
    "UNDER_INVESTIGATION",
    "CLEARED",
    "DISMISSED",
    "ESCALATED_TO_ACB",
}
VALID_PRIORITIES = {"critical", "high", "medium", "low"}


class ReviewUpdate(BaseModel):
    review_status:      str
    priority:           Optional[str] = None
    assigned_to:        Optional[str] = None
    case_notes:         Optional[str] = None
    evidence_links:     Optional[list[str]] = None
    decision_rationale: Optional[str] = None


class NoteEntry(BaseModel):
    text:       str
    author:     str = "user"
    created_at: Optional[str] = None


class NotesUpdate(BaseModel):
    note: str


class ReviewQueueItem(BaseModel):
    tender_id:          int
    title:              str
    department:         Optional[str]
    risk_score:         float
    risk_category:      str
    review_status:      str
    priority:           str = "medium"
    assigned_to:        Optional[str] = None
    reviewed_by:        Optional[str] = None
    reviewed_at:        Optional[str] = None
    decision_rationale: Optional[str] = None
    evidence_links:     list[str] = Field(default_factory=list)
    decision_history:   list[dict[str, Any]] = Field(default_factory=list)
    notes:              list[dict[str, Any]] = Field(default_factory=list)
    assessment_id:      int
    generated_at:       str
    days_ago:           int
    due_date:           Optional[str] = None
    days_remaining:     Optional[int] = None
    is_overdue:         bool = False
    flagged_factors:    list[str]


class ActivityOut(BaseModel):
    id:         int
    actor:      str
    action:     str
    category:   Optional[str]
    detail:     Optional[dict]
    created_at: str


class ActivityCreate(BaseModel):
    action:   str
    category: Optional[str] = None
    detail:   Optional[dict] = None


def _latest_ra(tender_id: int, db: Session) -> Optional[RiskAssessment]:
    return (
        db.query(RiskAssessment)
        .filter(RiskAssessment.tender_id == tender_id)
        .order_by(RiskAssessment.id.desc())
        .first()
    )


def _safe_json_list(raw: Optional[str]) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else [{"text": str(parsed), "author": "system"}]
    except Exception:
        return [{"text": raw, "author": "system"}]


@router.patch("/tenders/{tender_id}/review")
def update_review_status(
    tender_id: int,
    payload: ReviewUpdate,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    ra = _latest_ra(tender_id, db)
    if not ra:
        raise HTTPException(404, f"No assessment for tender {tender_id}")
    if payload.review_status not in VALID_REVIEW_STATUSES:
        raise HTTPException(422, f"review_status must be one of {sorted(VALID_REVIEW_STATUSES)}")
    if payload.priority and payload.priority.lower() not in VALID_PRIORITIES:
        raise HTTPException(422, f"priority must be one of {sorted(VALID_PRIORITIES)}")

    now = datetime.now(timezone.utc)
    ra.review_status = payload.review_status
    ra.reviewed_by = current_user.sub
    ra.reviewed_at = now
    if payload.priority:
        ra.priority = payload.priority.lower()
    if payload.assigned_to is not None:
        ra.assigned_to = payload.assigned_to.strip() or None
    if payload.evidence_links is not None:
        ra.evidence_links = json.dumps([u.strip() for u in payload.evidence_links if u and u.strip()])
    if payload.decision_rationale is not None:
        ra.decision_rationale = payload.decision_rationale.strip() or None

    if payload.case_notes and payload.case_notes.strip():
        notes = _safe_json_list(ra.notes)
        notes.append({
            "text": payload.case_notes.strip(),
            "author": current_user.sub,
            "created_at": now.isoformat(),
        })
        ra.notes = json.dumps(notes)

    history = _safe_json_list(ra.decision_history)
    history.append({
        "status": payload.review_status,
        "priority": ra.priority or "medium",
        "assigned_to": ra.assigned_to,
        "rationale": payload.decision_rationale or "",
        "actor": current_user.sub,
        "timestamp": now.isoformat(),
    })
    ra.decision_history = json.dumps(history)

    db.add(ActivityLog(
        actor=current_user.sub,
        action="review_status_change",
        category="review",
        detail=json.dumps({
            "tender_id": tender_id,
            "status": payload.review_status,
            "priority": ra.priority,
            "assigned_to": ra.assigned_to,
        }),
    ))
    record_event(
        action="CASE_REVIEW_UPDATED",
        entity_type="tender",
        entity_id=tender_id,
        actor=current_user.sub,
        detail=f"Status={payload.review_status}, priority={ra.priority}, assigned_to={ra.assigned_to or 'unassigned'}",
        db=db,
    )
    db.commit()
    return {
        "tender_id": tender_id,
        "review_status": ra.review_status,
        "priority": ra.priority,
        "assigned_to": ra.assigned_to,
        "reviewed_by": ra.reviewed_by,
        "decision_history": history,
    }


@router.get("/tenders/{tender_id}/notes", response_model=list[NoteEntry])
def get_notes(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    ra = _latest_ra(tender_id, db)
    if not ra or not ra.notes:
        return []
    entries = _safe_json_list(ra.notes)
    out: list[NoteEntry] = []
    for n in entries:
        if isinstance(n, dict) and "text" in n:
            out.append(NoteEntry(text=str(n["text"]), author=str(n.get("author", "system")), created_at=n.get("created_at")))
    return out


@router.patch("/tenders/{tender_id}/notes")
def append_note(
    tender_id: int,
    payload: NotesUpdate,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    ra = _latest_ra(tender_id, db)
    if not ra:
        raise HTTPException(404, f"No assessment for tender {tender_id}")
    existing = _safe_json_list(ra.notes)
    existing.append({
        "text": payload.note.strip(),
        "author": current_user.sub,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    ra.notes = json.dumps(existing)
    record_event(
        action="CASE_NOTE_ADDED",
        entity_type="tender",
        entity_id=tender_id,
        actor=current_user.sub,
        detail=f"Investigation note appended ({len(existing)} total).",
        db=db,
    )
    db.commit()
    return {"tender_id": tender_id, "note_count": len(existing)}


@router.get("/review/queue", response_model=list[ReviewQueueItem])
def get_review_queue(
    status: Optional[str] = Query(None),
    min_risk: float = Query(0.0, ge=0.0, le=100.0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Prioritized investigation queue sorted by risk score descending.
    Returns risk_score on 0–100 scale.
    """
    now = datetime.now(timezone.utc)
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
    if min_risk > 0:
        q = q.filter(RiskAssessment.risk_score >= (min_risk / 100.0))
    if status:
        q = q.filter(RiskAssessment.review_status == status)

    rows = q.order_by(RiskAssessment.risk_score.desc()).limit(limit).all()

    out: list[ReviewQueueItem] = []
    for (tender, ra) in rows:
        rcat = ra.risk_category.value if hasattr(ra.risk_category, "value") else str(ra.risk_category)
        rstatus = ra.review_status or "FLAGGED_FOR_AUDIT"
        if rstatus == "pending":
            rstatus = "FLAGGED_FOR_AUDIT"
        score_100 = round(ra.risk_score * 100.0, 2) if ra.risk_score <= 1.0 else round(ra.risk_score, 2)

        flagged: list[str] = []
        if ra.explanation_json:
            try:
                expl = json.loads(ra.explanation_json)
                subs = expl.get("sub_scores", {})
                flagged = [k for k, v in subs.items() if v >= 45]
                if expl.get("risk_category") == "insufficient_data":
                    rcat = "insufficient_data"
            except Exception:
                pass

        gen_at = ra.generated_at or now
        days_ago = max(0, (now.replace(tzinfo=None) - gen_at.replace(tzinfo=None)).days)
        default_prio = "critical" if score_100 >= 76 else "high" if score_100 >= 51 else "medium" if score_100 >= 26 else "low"
        eff_prio = ra.priority or default_prio
        sla_days = {"critical": 3, "high": 7, "medium": 14, "low": 30}.get(eff_prio, 14)
        due_dt = gen_at + timedelta(days=sla_days)
        days_rem = (due_dt.replace(tzinfo=None) - now.replace(tzinfo=None)).days
        closed_case = rstatus in {"CLEARED", "DISMISSED"}

        out.append(ReviewQueueItem(
            tender_id=tender.id,
            title=tender.title,
            department=tender.department,
            risk_score=score_100,
            risk_category=rcat,
            review_status=rstatus,
            priority=eff_prio,
            assigned_to=ra.assigned_to,
            reviewed_by=ra.reviewed_by,
            reviewed_at=ra.reviewed_at.isoformat() if ra.reviewed_at else None,
            decision_rationale=ra.decision_rationale,
            evidence_links=_safe_json_list(ra.evidence_links),
            decision_history=_safe_json_list(ra.decision_history),
            notes=_safe_json_list(ra.notes),
            assessment_id=ra.id,
            generated_at=gen_at.isoformat(),
            days_ago=days_ago,
            due_date=due_dt.isoformat(),
            days_remaining=0 if closed_case else days_rem,
            is_overdue=(not closed_case and days_rem < 0),
            flagged_factors=flagged,
        ))
    return out


@router.get("/activity", response_model=list[ActivityOut])
def list_activity(
    category: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    q = db.query(ActivityLog)
    if category:
        q = q.filter(ActivityLog.category == category)
    rows = q.order_by(ActivityLog.id.desc()).limit(limit).all()
    out = []
    for r in rows:
        detail = None
        if r.detail:
            try:
                detail = json.loads(r.detail)
            except Exception:
                detail = {"raw": r.detail}
        out.append(ActivityOut(
            id=r.id, actor=r.actor, action=r.action,
            category=r.category, detail=detail,
            created_at=r.created_at.isoformat() if r.created_at else "",
        ))
    return out


@router.post("/activity", response_model=ActivityOut, status_code=201)
def create_activity(
    payload: ActivityCreate,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    entry = ActivityLog(
        actor=current_user.sub,
        action=payload.action,
        category=payload.category,
        detail=json.dumps(payload.detail) if payload.detail else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    detail = json.loads(entry.detail) if entry.detail else None
    return ActivityOut(
        id=entry.id, actor=entry.actor, action=entry.action,
        category=entry.category, detail=detail,
        created_at=entry.created_at.isoformat(),
    )
