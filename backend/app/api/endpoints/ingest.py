"""
Bulk ingestion endpoints with persistent history, batch scoring intelligence,
and interactive record inspection for tenders, bids, and vendors.

POST   /api/v1/ingest/csv            — upload a CSV file
POST   /api/v1/ingest/excel          — upload an .xlsx file
GET    /api/v1/ingest/history        — list persistent upload history with analysis details & records
GET    /api/v1/ingest/stats          — cumulative ingestion statistics
DELETE /api/v1/ingest/history/{id}   — delete an upload history entry
POST   /api/v1/ingest/clear-history  — clear all ingestion history
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Literal, Optional, List, Dict

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB max upload size


def _sanitize_filename(name: Optional[str]) -> str:
    """Strip path traversal vectors, null bytes, and unsafe characters from filename."""
    if not name:
        return "unnamed_upload.csv"
    clean = os.path.basename(name.replace("\\", "/"))
    clean = re.sub(r"[^\w\.\-\_]", "_", clean)
    return clean[:128]


def _sanitize_cell_formulas(val: Any) -> Any:
    """Prevent CSV Formula Injection (DDE attacks) by prefixing suspect characters."""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{val}"
    return val


from app.core.database import get_db
from app.models.tender import Tender, TenderStatus
from app.models.bid import Bid
from app.models.vendor import Vendor
from app.models.activity_log import ActivityLog
from app.schemas.quarantine import (
    IngestSummary,
    IngestHistoryItem,
    IngestStatsResponse,
)
from app.services.validators import (
    validate_tender_row,
    validate_bid_row,
    validate_vendor_row,
)
from app.services.quarantine_svc import quarantine_row

logger = logging.getLogger(__name__)
router = APIRouter()

SheetType = Literal["tenders", "bids", "vendors"]


# ---------------------------------------------------------------------------
# Shared ingestion logic
# ---------------------------------------------------------------------------

def _dataframe_from_csv(content: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)


def _dataframe_from_excel(content: bytes, sheet_name: str) -> pd.DataFrame:
    try:
        return pd.read_excel(
            io.BytesIO(content),
            sheet_name=sheet_name,
            dtype=str,
            keep_default_na=False,
        )
    except Exception:
        # Fallback: read first sheet if named sheet not found
        return pd.read_excel(
            io.BytesIO(content),
            sheet_name=0,
            dtype=str,
            keep_default_na=False,
        )


def _compute_batch_analysis(
    sheet: SheetType,
    total_rows: int,
    accepted_count: int,
    quarantined_count: int,
    quarantine_reasons: Counter,
    quarantine_samples: list[dict],
    tender_data: dict,
    bid_data: dict,
    vendor_data: dict,
    accepted_records: list[dict],
) -> dict[str, Any]:
    """Compile rich statistical and domain analysis metrics for the ingested dataset."""
    pass_rate = round((accepted_count / total_rows * 100), 1) if total_rows > 0 else 0.0
    quarantine_rate = round((quarantined_count / total_rows * 100), 1) if total_rows > 0 else 0.0

    analysis: dict[str, Any] = {
        "sheet": sheet,
        "quality_score_pct": pass_rate,
        "pass_rate": pass_rate,
        "quarantine_rate": quarantine_rate,
        "quarantine_reasons": dict(quarantine_reasons.most_common(10)),
        "quarantine_samples": quarantine_samples[:10],
        "records": accepted_records,
    }

    if sheet == "tenders":
        vals = tender_data.get("values", [])
        total_val = sum(vals) if vals else 0.0
        avg_val = round(total_val / len(vals), 2) if vals else 0.0
        min_val = min(vals) if vals else 0.0
        max_val = max(vals) if vals else 0.0

        dept_counts = Counter(tender_data.get("departments", []))
        cat_counts = Counter(tender_data.get("categories", []))
        curr_counts = Counter(tender_data.get("currencies", []))

        dates_pub = [d for d in tender_data.get("pub_dates", []) if d]
        dates_dl = [d for d in tender_data.get("deadlines", []) if d]

        analysis["tender_analysis"] = {
            "total_estimated_value": total_val,
            "avg_estimated_value": avg_val,
            "min_estimated_value": min_val,
            "max_estimated_value": max_val,
            "department_breakdown": dict(dept_counts.most_common(8)),
            "category_breakdown": dict(cat_counts.most_common(8)),
            "currency_breakdown": dict(curr_counts.most_common(5)),
            "earliest_published": min(dates_pub) if dates_pub else None,
            "latest_deadline": max(dates_dl) if dates_dl else None,
            "ingested_tender_ids": tender_data.get("ids", []),
        }

        # Initial risk placeholder
        analysis["risk_analysis"] = {
            "scored_count": 0,
            "unscored_count": len(tender_data.get("ids", [])),
            "avg_risk_score": 0.0,
            "risk_distribution": {"critical": 0, "high": 0, "medium": 0, "low": 0, "unscored": len(tender_data.get("ids", []))},
        }

    elif sheet == "bids":
        amounts = bid_data.get("amounts", [])
        total_amt = sum(amounts) if amounts else 0.0
        avg_amt = round(total_amt / len(amounts), 2) if amounts else 0.0
        min_amt = min(amounts) if amounts else 0.0
        max_amt = max(amounts) if amounts else 0.0

        t_ids = bid_data.get("tender_ids", set())
        v_ids = bid_data.get("vendor_ids", set())
        winners = bid_data.get("winners_count", 0)

        win_rate = round((winners / accepted_count * 100), 1) if accepted_count > 0 else 0.0
        bids_per_tender = round(accepted_count / len(t_ids), 2) if len(t_ids) > 0 else 0.0

        analysis["bid_analysis"] = {
            "total_bid_amount": total_amt,
            "avg_bid_amount": avg_amt,
            "min_bid_amount": min_amt,
            "max_bid_amount": max_amt,
            "unique_tenders_count": len(t_ids),
            "unique_vendors_count": len(v_ids),
            "winning_bids_count": winners,
            "win_rate_pct": win_rate,
            "avg_bids_per_tender": bids_per_tender,
        }

    elif sheet == "vendors":
        new_cnt = vendor_data.get("new_count", 0)
        upd_cnt = vendor_data.get("updated_count", 0)
        directors_set = vendor_data.get("directors_set", set())
        total_links = vendor_data.get("total_director_links", 0)
        avg_directors = round(total_links / accepted_count, 1) if accepted_count > 0 else 0.0
        emails_cnt = vendor_data.get("emails_count", 0)

        analysis["vendor_analysis"] = {
            "new_vendors_registered": new_cnt,
            "existing_vendors_updated": upd_cnt,
            "unique_directors_cataloged": len(directors_set),
            "total_director_links": total_links,
            "avg_directors_per_vendor": avg_directors,
            "vendors_with_email_contact": emails_cnt,
            "email_contact_coverage_pct": round(emails_cnt / accepted_count * 100, 1) if accepted_count > 0 else 0.0,
        }

    return analysis


def _ingest_dataframe(
    df: pd.DataFrame,
    sheet: SheetType,
    filename: str,
    db: Session,
    actor: str = "admin",
) -> IngestSummary:
    """
    Validate every row in `df` and write accepted records to the DB,
    quarantined rows to quarantine_records, compute deep analysis, and log to ActivityLog.
    """
    summary = IngestSummary(
        source_file=filename,
        total_rows=len(df),
    )

    # Dedup tracking sets (per-batch, not per-DB)
    seen_titles: set[str] = set()
    seen_bid_keys: set[tuple] = set()
    seen_reg_numbers: set[str] = set()

    # Collectors for analysis
    quarantine_reasons = Counter()
    quarantine_samples: list[dict] = []
    accepted_records: list[dict] = []

    tender_data = {
        "values": [],
        "departments": [],
        "categories": [],
        "currencies": [],
        "pub_dates": [],
        "deadlines": [],
        "ids": [],
    }

    bid_data = {
        "amounts": [],
        "tender_ids": set(),
        "vendor_ids": set(),
        "winners_count": 0,
    }

    vendor_data = {
        "new_count": 0,
        "updated_count": 0,
        "directors_set": set(),
        "total_director_links": 0,
        "emails_count": 0,
    }

    rows = df.to_dict(orient="records")

    for idx, raw_row in enumerate(rows):
        # Normalise: replace empty strings with None for optional fields
        row = {k: (v if v != "" else None) for k, v in raw_row.items()}

        if sheet == "tenders":
            result = validate_tender_row(row, seen_titles)
            if not result.ok:
                qr = quarantine_row(
                    db, "tender", row, result.reason,
                    result.reason_detail, filename, idx,
                )
                summary.quarantined_rows += 1
                summary.quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({
                        "row_index": idx + 1,
                        "reason": reason_str,
                        "detail": result.reason_detail or "Schema validation failed",
                        "title": str(row.get("title") or "Unnamed"),
                    })
                continue

            obj = result.data
            tender = Tender(
                title=obj.title,
                department=obj.department,
                estimated_value=obj.estimated_value,
                currency=obj.currency,
                published_date=obj.published_date,
                deadline=obj.deadline,
                category=obj.category,
                description=obj.description,
                source_document_url=obj.source_document_url,
                status=obj.status,
                source="synthetic",
            )
            db.add(tender)
            db.flush()
            summary.accepted_tenders += 1

            # Track stats
            if obj.estimated_value is not None:
                tender_data["values"].append(float(obj.estimated_value))
            if obj.department:
                tender_data["departments"].append(obj.department)
            if obj.category:
                cat_str = obj.category.value if hasattr(obj.category, "value") else str(obj.category)
                tender_data["categories"].append(cat_str)
            if obj.currency:
                tender_data["currencies"].append(obj.currency)
            if obj.published_date:
                tender_data["pub_dates"].append(obj.published_date.strftime("%Y-%m-%d") if hasattr(obj.published_date, "strftime") else str(obj.published_date))
            if obj.deadline:
                tender_data["deadlines"].append(obj.deadline.strftime("%Y-%m-%d") if hasattr(obj.deadline, "strftime") else str(obj.deadline))
            tender_data["ids"].append(tender.id)

            accepted_records.append({
                "id": tender.id,
                "title": tender.title,
                "department": tender.department or "Unassigned",
                "estimated_value": tender.estimated_value,
                "currency": tender.currency or "USD",
                "published_date": tender.published_date.isoformat() if hasattr(tender.published_date, "isoformat") else str(tender.published_date) if tender.published_date else None,
                "deadline": tender.deadline.isoformat() if hasattr(tender.deadline, "isoformat") else str(tender.deadline) if tender.deadline else None,
                "category": tender.category.value if hasattr(tender.category, "value") else str(tender.category) if tender.category else None,
                "status": tender.status.value if hasattr(tender.status, "value") else str(tender.status) if tender.status else "open",
                "risk_score": tender.risk_score,
            })

        elif sheet == "bids":
            # 1. Resolve vendor_id if vendor_name is provided
            v_id_val = row.get("vendor_id")
            resolved_vendor_name = None
            if v_id_val is None or str(v_id_val).strip() == "":
                v_name = row.get("vendor_name") or row.get("supplier_name") or row.get("vendor")
                if v_name and str(v_name).strip():
                    v_name_clean = str(v_name).strip()
                    resolved_vendor_name = v_name_clean
                    existing_v = (
                        db.query(Vendor)
                        .filter(func.lower(Vendor.name) == v_name_clean.lower())
                        .first()
                    )
                    if existing_v:
                        row["vendor_id"] = existing_v.id
                    else:
                        h = hashlib.sha256(v_name_clean.upper().encode()).hexdigest()[:8].upper()
                        reg_num = f"VEN-SYN-{h}"
                        existing_reg = db.query(Vendor).filter(Vendor.registration_number == reg_num).first()
                        if existing_reg:
                            reg_num = f"{reg_num}-{idx}"
                        new_v = Vendor(name=v_name_clean, registration_number=reg_num, source="synthetic")
                        db.add(new_v)
                        db.flush()
                        row["vendor_id"] = new_v.id

            # 2. Resolve tender_id if provided as a string reference (e.g. "TND-9001")
            t_id_val = row.get("tender_id")
            resolved_tender_title = None
            if t_id_val is not None:
                t_str = str(t_id_val).strip()
                if not t_str.isdigit():
                    matched_t = (
                        db.query(Tender)
                        .filter(
                            (Tender.source_document_url == f"ref://{t_str}")
                            | (Tender.source_document_url.ilike(f"%{t_str}%"))
                            | (Tender.title.ilike(f"%{t_str}%"))
                            | (Tender.description.ilike(f"%{t_str}%"))
                        )
                        .first()
                    )
                    if not matched_t:
                        # Auto-create stub tender with reference so bid is linked
                        matched_t = Tender(
                            title=f"Tender {t_str}",
                            department="Unspecified",
                            currency="USD",
                            source_document_url=f"ref://{t_str}",
                            status=TenderStatus.OPEN,
                            source="synthetic",
                        )
                        db.add(matched_t)
                        db.flush()
                    row["tender_id"] = matched_t.id
                    resolved_tender_title = matched_t.title

            result = validate_bid_row(row, seen_bid_keys)
            if not result.ok:
                qr = quarantine_row(
                    db, "bid", row, result.reason,
                    result.reason_detail, filename, idx,
                )
                summary.quarantined_rows += 1
                summary.quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({
                        "row_index": idx + 1,
                        "reason": reason_str,
                        "detail": result.reason_detail or "Bid validation error",
                        "bid_amount": str(row.get("bid_amount") or "N/A"),
                    })
                continue

            obj = result.data
            existing_bid = (
                db.query(Bid)
                .filter(Bid.tender_id == obj.tender_id, Bid.vendor_id == obj.vendor_id)
                .first()
            )
            if existing_bid:
                existing_bid.bid_amount = obj.bid_amount
                existing_bid.submission_date = obj.submission_date
                existing_bid.is_winner = obj.is_winner
                existing_bid.technical_score = obj.technical_score
                existing_bid.financial_score = obj.financial_score
                db.flush()
                bid_id = existing_bid.id
            else:
                bid = Bid(
                    tender_id=obj.tender_id,
                    vendor_id=obj.vendor_id,
                    bid_amount=obj.bid_amount,
                    submission_date=obj.submission_date,
                    is_winner=obj.is_winner,
                    technical_score=obj.technical_score,
                    financial_score=obj.financial_score,
                    source="synthetic",
                )
                db.add(bid)
                db.flush()
                bid_id = bid.id
            summary.accepted_bids += 1

            # Track stats
            if obj.bid_amount is not None:
                bid_data["amounts"].append(float(obj.bid_amount))
            bid_data["tender_ids"].add(obj.tender_id)
            bid_data["vendor_ids"].add(obj.vendor_id)
            if obj.is_winner:
                bid_data["winners_count"] += 1

            # Lookup names if not already resolved
            if not resolved_tender_title:
                t_obj = db.query(Tender.title).filter(Tender.id == obj.tender_id).first()
                resolved_tender_title = t_obj[0] if t_obj else f"Tender #{obj.tender_id}"
            if not resolved_vendor_name:
                v_obj = db.query(Vendor.name).filter(Vendor.id == obj.vendor_id).first()
                resolved_vendor_name = v_obj[0] if v_obj else f"Vendor #{obj.vendor_id}"

            accepted_records.append({
                "id": bid_id,
                "tender_id": obj.tender_id,
                "tender_title": resolved_tender_title,
                "vendor_id": obj.vendor_id,
                "vendor_name": resolved_vendor_name,
                "bid_amount": obj.bid_amount,
                "is_winner": obj.is_winner,
                "submission_date": obj.submission_date.isoformat() if hasattr(obj.submission_date, "isoformat") else str(obj.submission_date) if obj.submission_date else None,
                "technical_score": obj.technical_score,
                "financial_score": obj.financial_score,
            })

        elif sheet == "vendors":
            result = validate_vendor_row(row, seen_reg_numbers)
            if not result.ok:
                qr = quarantine_row(
                    db, "vendor", row, result.reason,
                    result.reason_detail, filename, idx,
                )
                summary.quarantined_rows += 1
                summary.quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({
                        "row_index": idx + 1,
                        "reason": reason_str,
                        "detail": result.reason_detail or "Vendor validation error",
                        "vendor_name": str(row.get("name") or "Unnamed"),
                    })
                continue

            obj = result.data
            # Upsert by registration_number
            existing = (
                db.query(Vendor)
                .filter(Vendor.registration_number == obj.registration_number)
                .first()
            )
            if existing:
                # Update mutable fields
                existing.name = obj.name
                existing.address = obj.address
                existing.incorporation_date = obj.incorporation_date
                existing.directors = json.dumps(obj.directors)
                existing.contact_email = obj.contact_email
                db.flush()
                vendor_id = existing.id
                vendor_data["updated_count"] += 1
            else:
                vendor = Vendor(
                    name=obj.name,
                    registration_number=obj.registration_number,
                    address=obj.address,
                    incorporation_date=obj.incorporation_date,
                    directors=json.dumps(obj.directors),
                    contact_email=obj.contact_email,
                )
                db.add(vendor)
                db.flush()
                vendor_id = vendor.id
                vendor_data["new_count"] += 1
            summary.accepted_vendors += 1

            # Track stats
            if obj.directors:
                for d in obj.directors:
                    if d and str(d).strip():
                        vendor_data["directors_set"].add(str(d).strip())
                vendor_data["total_director_links"] += len(obj.directors)
            if obj.contact_email:
                vendor_data["emails_count"] += 1

            accepted_records.append({
                "id": vendor_id,
                "name": obj.name,
                "registration_number": obj.registration_number,
                "contact_email": obj.contact_email or "N/A",
                "address": obj.address or "N/A",
                "incorporation_date": obj.incorporation_date.isoformat() if hasattr(obj.incorporation_date, "isoformat") else str(obj.incorporation_date) if obj.incorporation_date else None,
                "directors": obj.directors or [],
            })

    db.commit()

    accepted_total = summary.accepted_tenders + summary.accepted_bids + summary.accepted_vendors
    analysis = _compute_batch_analysis(
        sheet=sheet,
        total_rows=summary.total_rows,
        accepted_count=accepted_total,
        quarantined_count=summary.quarantined_rows,
        quarantine_reasons=quarantine_reasons,
        quarantine_samples=quarantine_samples,
        tender_data=tender_data,
        bid_data=bid_data,
        vendor_data=vendor_data,
        accepted_records=accepted_records,
    )
    summary.analysis = analysis

    # Persist in ActivityLog
    activity_entry = ActivityLog(
        actor=actor,
        action=f"upload_{sheet}",
        category="ingestion",
        detail=json.dumps({
            "source_file": filename,
            "sheet": sheet,
            "total_rows": summary.total_rows,
            "accepted_tenders": summary.accepted_tenders,
            "accepted_bids": summary.accepted_bids,
            "accepted_vendors": summary.accepted_vendors,
            "quarantined_rows": summary.quarantined_rows,
            "quarantine_ids": summary.quarantine_ids,
            "analysis": analysis,
        }),
    )
    db.add(activity_entry)
    db.commit()
    db.refresh(activity_entry)
    summary.activity_id = activity_entry.id

    return summary


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/csv", response_model=IngestSummary, summary="Ingest CSV file")
async def ingest_csv(
    file: UploadFile = File(..., description="CSV file to ingest"),
    sheet: SheetType = Query("tenders", description="Record type: tenders | bids | vendors"),
    db: Session = Depends(get_db),
):
    """
    Upload a CSV file and bulk-import rows.
    Valid rows are written to the database, rejected rows are quarantined,
    full analysis metadata is computed and saved to persistent ingestion history.
    """
    safe_name = _sanitize_filename(file.filename)
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File must be a .csv")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    try:
        df = _dataframe_from_csv(content)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse CSV: {exc}")

    return _ingest_dataframe(df, sheet, safe_name, db)


@router.post("/excel", response_model=IngestSummary, summary="Ingest Excel (.xlsx) file")
async def ingest_excel(
    file: UploadFile = File(..., description=".xlsx file to ingest"),
    sheet: SheetType = Query("tenders", description="Record type: tenders | bids | vendors"),
    db: Session = Depends(get_db),
):
    """
    Upload an Excel (.xlsx) file and bulk-import rows.
    """
    safe_name = _sanitize_filename(file.filename)
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="File must be .xlsx or .xls")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    try:
        df = _dataframe_from_excel(content, sheet)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse Excel file: {exc}")

    return _ingest_dataframe(df, sheet, safe_name, db)


@router.get("/history", response_model=List[IngestHistoryItem], summary="Get persistent upload history")
def get_ingest_history(
    sheet: Optional[str] = Query(None, description="Filter by sheet type: tenders | bids | vendors"),
    limit: int = Query(50, ge=1, le=200),
    skip: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    Fetch persistent upload history records with complete analysis details,
    dynamically enriched with latest risk scores and contained records.
    """
    q = (
        db.query(ActivityLog)
        .filter(
            (ActivityLog.category == "ingestion")
            | (ActivityLog.action.like("upload_%"))
        )
        .order_by(ActivityLog.id.desc())
    )

    rows = q.offset(skip).limit(limit).all()
    history_items: list[IngestHistoryItem] = []

    for r in rows:
        detail: dict[str, Any] = {}
        if r.detail:
            try:
                detail = json.loads(r.detail)
            except Exception:
                detail = {"raw": r.detail}

        item_sheet = detail.get("sheet") or r.action.replace("upload_", "")
        if sheet and sheet != "all" and item_sheet != sheet:
            continue

        analysis = detail.get("analysis") or {}

        # Dynamically enrich risk score analysis for tenders
        if item_sheet == "tenders":
            tender_analysis = analysis.get("tender_analysis") or {}
            t_ids = tender_analysis.get("ingested_tender_ids", [])

            if t_ids:
                tender_rows = (
                    db.query(Tender.id, Tender.title, Tender.department, Tender.estimated_value, Tender.currency, Tender.status, Tender.risk_score)
                    .filter(Tender.id.in_(t_ids))
                    .all()
                )
                scored = [t for t in tender_rows if t.risk_score is not None]
                scores = [t.risk_score * 100 for t in scored]
                avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0

                crit_cnt = sum(1 for s in scores if s >= 76)
                high_cnt = sum(1 for s in scores if 51 <= s < 76)
                med_cnt = sum(1 for s in scores if 26 <= s < 51)
                low_cnt = sum(1 for s in scores if s < 26)
                unscored_cnt = len(tender_rows) - len(scored)

                analysis["risk_analysis"] = {
                    "scored_count": len(scored),
                    "unscored_count": unscored_cnt,
                    "avg_risk_score": avg_score,
                    "risk_distribution": {
                        "critical": crit_cnt,
                        "high": high_cnt,
                        "medium": med_cnt,
                        "low": low_cnt,
                        "unscored": unscored_cnt,
                    },
                }

                # Update records array in analysis if needed
                records_list = analysis.get("records") or []
                if not records_list or len(records_list) < len(tender_rows):
                    records_list = [
                        {
                            "id": t.id,
                            "title": t.title,
                            "department": t.department or "Unassigned",
                            "estimated_value": t.estimated_value,
                            "currency": t.currency or "USD",
                            "status": t.status.value if hasattr(t.status, "value") else str(t.status) if t.status else "open",
                            "risk_score": t.risk_score,
                        }
                        for t in tender_rows
                    ]
                    analysis["records"] = records_list
                else:
                    # Enrich existing records with updated risk scores
                    score_map = {t.id: t.risk_score for t in tender_rows}
                    for rec in records_list:
                        rec_id = rec.get("id")
                        if rec_id in score_map:
                            rec["risk_score"] = score_map[rec_id]

        history_items.append(
            IngestHistoryItem(
                id=r.id,
                source_file=detail.get("source_file") or detail.get("file") or f"upload_{r.id}.csv",
                sheet=item_sheet,
                total_rows=int(detail.get("total_rows") or 0),
                accepted_tenders=int(detail.get("accepted_tenders") or 0),
                accepted_bids=int(detail.get("accepted_bids") or 0),
                accepted_vendors=int(detail.get("accepted_vendors") or 0),
                quarantined_rows=int(detail.get("quarantined_rows") or 0),
                quarantine_ids=detail.get("quarantine_ids") or [],
                analysis=analysis,
                created_at=r.created_at.isoformat() if r.created_at else datetime.now(timezone.utc).isoformat(),
                actor=r.actor or "admin",
            )
        )

    return history_items


@router.get("/stats", response_model=IngestStatsResponse, summary="Get cumulative ingestion statistics")
def get_ingest_stats(db: Session = Depends(get_db)):
    """
    Get aggregated statistics across all historical uploads.
    """
    rows = (
        db.query(ActivityLog)
        .filter(
            (ActivityLog.category == "ingestion")
            | (ActivityLog.action.like("upload_%"))
        )
        .order_by(ActivityLog.id.desc())
        .all()
    )

    total_uploads = len(rows)
    cumulative_rows = 0
    accepted_tenders = 0
    accepted_bids = 0
    accepted_vendors = 0
    total_quarantined = 0
    last_upload_at = None

    if rows and rows[0].created_at:
        last_upload_at = rows[0].created_at.isoformat()

    for r in rows:
        if r.detail:
            try:
                d = json.loads(r.detail)
                cumulative_rows += int(d.get("total_rows") or 0)
                accepted_tenders += int(d.get("accepted_tenders") or 0)
                accepted_bids += int(d.get("accepted_bids") or 0)
                accepted_vendors += int(d.get("accepted_vendors") or 0)
                total_quarantined += int(d.get("quarantined_rows") or 0)
            except Exception:
                pass

    total_accepted = accepted_tenders + accepted_bids + accepted_vendors
    overall_quality_pct = (
        round((total_accepted / cumulative_rows * 100), 1)
        if cumulative_rows > 0
        else 100.0
    )

    return IngestStatsResponse(
        total_uploads=total_uploads,
        cumulative_rows=cumulative_rows,
        accepted_tenders=accepted_tenders,
        accepted_bids=accepted_bids,
        accepted_vendors=accepted_vendors,
        total_quarantined=total_quarantined,
        overall_quality_pct=overall_quality_pct,
        last_upload_at=last_upload_at,
    )


@router.delete("/history/{activity_id}", summary="Delete an upload history record")
def delete_ingest_history(activity_id: int, db: Session = Depends(get_db)):
    """
    Delete a specific upload history entry from the log.
    """
    row = db.query(ActivityLog).filter(ActivityLog.id == activity_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Ingestion history entry not found")
    db.delete(row)
    db.commit()
    return {"ok": True, "deleted_id": activity_id}


@router.post("/clear-history", summary="Clear all ingestion history")
def clear_ingest_history(db: Session = Depends(get_db)):
    """
    Clear all ingestion history records from the activity log.
    """
    db.query(ActivityLog).filter(
        (ActivityLog.category == "ingestion")
        | (ActivityLog.action.like("upload_%"))
    ).delete(synchronize_session=False)
    db.commit()
    return {"ok": True, "message": "Ingestion history cleared successfully"}
