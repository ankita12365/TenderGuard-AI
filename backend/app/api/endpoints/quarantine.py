"""
Quarantine management endpoints.

GET  /api/v1/quarantine          — list pending quarantine records
GET  /api/v1/quarantine/{id}     — get a single record
PATCH /api/v1/quarantine/{id}    — update status (pending → resolved/rejected)
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.quarantine import QuarantineRecord, QuarantineStatus
from app.schemas.quarantine import QuarantineRecordRead, QuarantineStatusUpdate

router = APIRouter()


@router.get("", response_model=List[QuarantineRecordRead])
def list_quarantine(
    status:      Optional[str] = Query(None, description="Filter by status: pending|resolved|rejected"),
    entity_type: Optional[str] = Query(None, description="Filter by entity type: tender|bid|vendor"),
    skip:  int = Query(0,  ge=0),
    limit: int = Query(50, ge=1, le=200),
    db:    Session = Depends(get_db),
):
    """List quarantine records, optionally filtered by status and/or entity type."""
    q = db.query(QuarantineRecord)
    if status:
        try:
            q = q.filter(QuarantineRecord.status == QuarantineStatus(status))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Unknown status: {status!r}")
    if entity_type:
        q = q.filter(QuarantineRecord.entity_type == entity_type)
    return q.order_by(QuarantineRecord.id.desc()).offset(skip).limit(limit).all()


@router.get("/{record_id}", response_model=QuarantineRecordRead)
def get_quarantine_record(record_id: int, db: Session = Depends(get_db)):
    """Return a single quarantine record by ID."""
    record = db.query(QuarantineRecord).filter(QuarantineRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Quarantine record not found")
    return record


@router.patch("/{record_id}", response_model=QuarantineRecordRead)
def update_quarantine_status(
    record_id: int,
    payload:   QuarantineStatusUpdate,
    db:        Session = Depends(get_db),
):
    """Update the status of a quarantine record (e.g. mark as resolved or rejected)."""
    record = db.query(QuarantineRecord).filter(QuarantineRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Quarantine record not found")

    record.status = payload.status
    if payload.status == QuarantineStatus.RESOLVED:
        from datetime import datetime, timezone
        record.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(record)
    return record
