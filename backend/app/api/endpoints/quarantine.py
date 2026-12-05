"""
Quarantine management, export, and correction endpoints.

GET   /api/v1/quarantine             — list quarantine records
GET   /api/v1/quarantine/export      — download CSV report of quarantined records
GET   /api/v1/quarantine/{id}        — get a single record
PATCH /api/v1/quarantine/{id}        — update status (pending -> resolved/rejected)
POST  /api/v1/quarantine/{id}/resolve — edit & re-ingest a quarantined row
"""
from __future__ import annotations

import csv
import io
import json
import logging
from datetime import datetime, timezone
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.models.bid import Bid
from app.models.quarantine import QuarantineReason, QuarantineRecord, QuarantineStatus
from app.models.tender import Tender
from app.models.vendor import Vendor
from app.schemas.quarantine import QuarantineRecordRead, QuarantineStatusUpdate
from app.services.audit import record_event
from app.services.validators import validate_bid_row, validate_tender_row, validate_vendor_row

logger = logging.getLogger(__name__)
router = APIRouter()


def _csv_safe(val: Any) -> str:
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


class QuarantineResolveRequest(BaseModel):
    corrected_data: dict[str, Any]
    provenance: str = "user_upload"


@router.get("/export", summary="Download invalid-record report as CSV")
def export_quarantine_csv(
    status: Optional[str] = Query("pending"),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    q = db.query(QuarantineRecord)
    if status and status != "all":
        try:
            q = q.filter(QuarantineRecord.status == QuarantineStatus(status))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Unknown status: {status!r}")

    rows = q.order_by(QuarantineRecord.id.desc()).limit(2000).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "source_file", "source_row", "entity_type", "reason", "reason_detail", "status", "created_at", "raw_data"])
    for r in rows:
        reason_s = r.reason.value if hasattr(r.reason, "value") else str(r.reason)
        status_s = r.status.value if hasattr(r.status, "value") else str(r.status)
        writer.writerow([
            r.id,
            _csv_safe(r.source_file),
            r.source_row,
            _csv_safe(r.entity_type),
            _csv_safe(reason_s),
            _csv_safe(r.reason_detail),
            _csv_safe(status_s),
            r.created_at.isoformat() if r.created_at else "",
            _csv_safe(r.raw_data),
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="tenderguard_quarantine_report.csv"',
            "Cache-Control": "no-cache",
        },
    )


@router.get("", response_model=List[QuarantineRecordRead])
def list_quarantine(
    status:      Optional[str] = Query(None, description="Filter by status: pending|resolved|rejected"),
    entity_type: Optional[str] = Query(None, description="Filter by entity type: tender|bid|vendor|vendor_relationship|historical_award"),
    skip:  int = Query(0,  ge=0),
    limit: int = Query(50, ge=1, le=200),
    db:    Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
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
def get_quarantine_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    record = db.query(QuarantineRecord).filter(QuarantineRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Quarantine record not found")
    return record


@router.patch("/{record_id}", response_model=QuarantineRecordRead)
def update_quarantine_status(
    record_id: int,
    payload:   QuarantineStatusUpdate,
    db:        Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    record = db.query(QuarantineRecord).filter(QuarantineRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Quarantine record not found")

    record.status = payload.status
    if payload.status in (QuarantineStatus.RESOLVED, QuarantineStatus.REJECTED):
        record.resolved_at = datetime.now(timezone.utc)

    record_event(
        action="QUARANTINE_STATUS_UPDATED",
        entity_type="quarantine",
        entity_id=record.id,
        actor=current_user.sub,
        detail=f"Quarantine record #{record.id} marked {payload.status.value}.",
        db=db,
    )
    db.commit()
    db.refresh(record)
    return record


@router.post("/{record_id}/resolve", response_model=QuarantineRecordRead)
def resolve_and_reingest_quarantine(
    record_id: int,
    payload: QuarantineResolveRequest,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Validate corrected row data and re-import it into the database.
    Marks the quarantine record RESOLVED only if validation & DB FK checks succeed.
    """
    record = db.query(QuarantineRecord).filter(QuarantineRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Quarantine record not found")

    row = dict(payload.corrected_data)
    etype = (record.entity_type or "").lower()
    prov = payload.provenance if payload.provenance in {"user_upload", "public_dataset", "verified", "synthetic"} else "user_upload"

    if etype == "tender":
        res = validate_tender_row(row)
        if not res.ok:
            raise HTTPException(status_code=422, detail=res.reason_detail)
        obj = res.data
        t = Tender(
            title=obj.title, department=obj.department, estimated_value=obj.estimated_value,
            currency=obj.currency, published_date=obj.published_date, deadline=obj.deadline,
            category=obj.category, description=obj.description,
            source_document_url=obj.source_document_url, status=obj.status, source=prov,
        )
        db.add(t)
        db.flush()
        created_id = t.id
    elif etype == "vendor":
        res = validate_vendor_row(row)
        if not res.ok:
            raise HTTPException(status_code=422, detail=res.reason_detail)
        obj = res.data
        v = Vendor(
            name=obj.name, registration_number=obj.registration_number, address=obj.address,
            incorporation_date=obj.incorporation_date, directors=json.dumps(obj.directors),
            contact_email=obj.contact_email, source=prov,
        )
        db.add(v)
        db.flush()
        created_id = v.id
    elif etype == "bid":
        res = validate_bid_row(row)
        if not res.ok:
            raise HTTPException(status_code=422, detail=res.reason_detail)
        obj = res.data
        if not db.query(Tender.id).filter(Tender.id == obj.tender_id).first():
            raise HTTPException(status_code=422, detail=f"Tender ID {obj.tender_id} does not exist.")
        if not db.query(Vendor.id).filter(Vendor.id == obj.vendor_id).first():
            raise HTTPException(status_code=422, detail=f"Vendor ID {obj.vendor_id} does not exist.")
        b = Bid(
            tender_id=obj.tender_id, vendor_id=obj.vendor_id, bid_amount=obj.bid_amount,
            submission_date=obj.submission_date, is_winner=obj.is_winner,
            technical_score=obj.technical_score, financial_score=obj.financial_score, source=prov,
        )
        db.add(b)
        db.flush()
        created_id = b.id
    else:
        raise HTTPException(status_code=400, detail=f"Correction re-ingest not supported for entity_type={etype!r}.")

    record.raw_data = json.dumps(row, default=str)
    record.status = QuarantineStatus.RESOLVED
    record.resolved_at = datetime.now(timezone.utc)
    record_event(
        action="QUARANTINE_RESOLVED",
        entity_type=etype,
        entity_id=created_id,
        actor=current_user.sub,
        detail=f"Quarantine record #{record.id} corrected and committed as {etype} #{created_id}.",
        db=db,
    )
    db.commit()
    db.refresh(record)
    return record
