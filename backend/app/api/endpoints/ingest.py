"""
Unified Data Import Centre Endpoints — TenderGuard AI.

Supports:
  1. Tenders CSV / Excel
  2. Vendors CSV / Excel
  3. Bids CSV / Excel
  4. Vendor Relationships CSV / Excel
  5. Historical Procurement Awards CSV / Excel
  6. Multi-Sheet Procurement Excel Workbooks (`multi_sheet`)
  7. Preview, column mapping, idempotent SHA-256 deduplication,
     background job progress, rollback, templates (CSV + XLSX), and demo downloads.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

import pandas as pd
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from openpyxl import Workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.security import TokenPayload, get_current_user, require_admin
from app.core.config import settings
from app.models.activity_log import ActivityLog
from app.models.bid import Bid
from app.models.bid import Bid
from app.models.boq_item import BoqItem
from app.models.ingest_job import IngestJob
from app.models.quarantine import QuarantineReason
from app.models.tender import Tender, TenderCategory, TenderStatus
from app.models.vendor import Vendor
from app.models.vendor_relationship import VendorRelationship
from app.schemas.quarantine import (
    IngestHistoryItem,
    IngestStatsResponse,
    IngestSummary,
)
from app.services.audit import record_event
from app.services.quarantine_svc import quarantine_row
from app.services.validators import (
    validate_bid_row,
    validate_boq_row,
    validate_historical_award_row,
    validate_relationship_row,
    validate_tender_row,
    validate_vendor_row,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# File size limit from configuration (default 50 MB)
MAX_FILE_SIZE_BYTES = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

SheetType = Literal[
    "tenders",
    "bids",
    "vendors",
    "vendor_relationships",
    "historical_awards",
    "boq_items",
    "multi_sheet",
]
ALLOWED_PROVENANCE = {"user_upload", "public_dataset", "verified", "synthetic"}

BASE_DIR = Path(__file__).resolve().parents[4]
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
if not SAMPLE_DATA_DIR.exists():
    # Container mounts at /app; check /app/sample_data or parent
    alt = Path(__file__).resolve().parents[3] / "sample_data"
    if alt.exists():
        SAMPLE_DATA_DIR = alt


def _sanitize_filename(name: Optional[str]) -> str:
    if not name:
        return "unnamed_upload.csv"
    clean = os.path.basename(name.replace("\\", "/"))
    clean = re.sub(r"[^\w\.\-\_]", "_", clean)
    return clean[:128]


def _sanitize_cell_formulas(val: Any) -> Any:
    """Prevent CSV/Spreadsheet Formula Injection (DDE attacks)."""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{val}"
    return val


def _sanitize_row_dict(raw_row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in raw_row.items():
        key = str(k).strip()
        if v is None or (isinstance(v, str) and v.strip() == ""):
            out[key] = None
        elif isinstance(v, str):
            out[key] = _sanitize_cell_formulas(v.strip())
        else:
            out[key] = v
    return out


async def _read_validated_upload(file: UploadFile, expected_kinds: tuple[str, ...]) -> tuple[bytes, str, str]:
    """Stream-read up to MAX_FILE_SIZE_BYTES and verify extension + magic bytes."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    safe_name = _sanitize_filename(file.filename)
    lower_name = file.filename.lower()

    if "csv" in expected_kinds and lower_name.endswith(".csv"):
        kind = "csv"
    elif "excel" in expected_kinds and lower_name.endswith((".xlsx", ".xls")):
        kind = "excel"
    else:
        allowed_exts = []
        if "csv" in expected_kinds:
            allowed_exts.append(".csv")
        if "excel" in expected_kinds:
            allowed_exts.extend([".xlsx", ".xls"])
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Expected: {', '.join(allowed_exts)}")

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Uploaded file exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if kind == "excel":
        is_xlsx = content.startswith(b"PK\x03\x04") or content.startswith(b"PK\x05\x06")
        is_xls = content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
        if not (is_xlsx or is_xls):
            raise HTTPException(status_code=400, detail="Invalid Excel file header (magic bytes check failed).")
    else:
        if b"\x00" in content[:4096]:
            raise HTTPException(status_code=400, detail="Invalid CSV file: binary NUL bytes detected.")

    return content, safe_name, kind


def _dataframe_from_csv(content: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)


def _dataframe_from_excel(content: bytes, sheet_name: str) -> pd.DataFrame:
    xl = pd.ExcelFile(io.BytesIO(content))
    target = None
    for s in xl.sheet_names:
        if s.strip().lower() == sheet_name.strip().lower():
            target = s
            break
    if target is None:
        target = xl.sheet_names[0]
    return pd.read_excel(xl, sheet_name=target, dtype=str, keep_default_na=False)


def _apply_column_mapping(df: pd.DataFrame, mapping: Optional[dict[str, str]]) -> pd.DataFrame:
    if not mapping:
        return df
    clean_map = {str(src).strip(): str(dst).strip() for src, dst in mapping.items() if dst}
    return df.rename(columns=clean_map)


# ---------------------------------------------------------------------------
# Column schemas & templates
# ---------------------------------------------------------------------------

_TEMPLATE_SCHEMAS: dict[str, list[dict[str, Any]]] = {
    "tenders": [
        {"column": "tender_id",           "required": False, "type": "string",  "example": "TND-2025-001", "notes": "Optional external reference ID stored as ref://<id> for cross-sheet bid matching."},
        {"column": "title",               "required": True,  "type": "string",  "example": "Highway Phase 3 Rehabilitation", "notes": "Full tender title (max 500 chars)."},
        {"column": "department",          "required": False, "type": "string",  "example": "Ministry of Infrastructure", "notes": "Issuing agency or ministry."},
        {"column": "estimated_value",     "required": False, "type": "number",  "example": "18500000", "notes": "Numeric contract estimate (>= 0)."},
        {"column": "currency",            "required": False, "type": "string",  "example": "USD", "notes": "ISO-4217 currency code."},
        {"column": "published_date",      "required": False, "type": "date",    "example": "2025-01-15", "notes": "YYYY-MM-DD."},
        {"column": "deadline",            "required": False, "type": "date",    "example": "2025-03-01", "notes": "YYYY-MM-DD (>= published_date)."},
        {"column": "category",            "required": False, "type": "enum",    "example": "construction", "notes": "construction|it_services|consulting|supplies|healthcare|infrastructure|education|defence|other"},
        {"column": "description",         "required": False, "type": "string",  "example": "Rehabilitation of 120km highway corridor.", "notes": "Used for NLP extraction."},
        {"column": "source_document_url", "required": False, "type": "string",  "example": "https://procurement.gov/TND-2025-001.pdf", "notes": "Document URI or ref."},
        {"column": "status",              "required": False, "type": "enum",    "example": "open", "notes": "open|closed|awarded|cancelled"},
    ],
    "vendors": [
        {"column": "vendor_id",           "required": False, "type": "string",  "example": "VEN-001", "notes": "Optional external vendor reference for multi-sheet mapping."},
        {"column": "name",                "required": True,  "type": "string",  "example": "Apex Construction Ltd", "notes": "Full legal company name."},
        {"column": "registration_number", "required": True,  "type": "string",  "example": "REG-2018-00421", "notes": "Unique government registration / UEN."},
        {"column": "address",             "required": False, "type": "string",  "example": "14 Industrial Ave", "notes": "Registered business address."},
        {"column": "incorporation_date",  "required": False, "type": "date",    "example": "2010-06-15", "notes": "YYYY-MM-DD."},
        {"column": "directors",           "required": False, "type": "string",  "example": "Alice Kamau, John Doe", "notes": "Comma-separated or JSON array."},
        {"column": "contact_email",       "required": False, "type": "email",   "example": "bids@apex-demo.example", "notes": "Valid email address."},
    ],
    "bids": [
        {"column": "tender_id",       "required": True,  "type": "string/int", "example": "TND-2025-001", "notes": "Existing tender DB ID, external ref, or exact title. Unresolvable IDs are quarantined."},
        {"column": "vendor_id",       "required": False, "type": "string/int", "example": "REG-2018-00421", "notes": "Existing vendor DB ID, registration_number, or exact vendor_name."},
        {"column": "vendor_name",     "required": False, "type": "string",     "example": "Apex Construction Ltd", "notes": "Exact existing vendor name if vendor_id omitted. Unresolvable vendors are quarantined."},
        {"column": "bid_amount",      "required": True,  "type": "number",     "example": "17800000", "notes": "Must be > 0."},
        {"column": "submission_date", "required": False, "type": "date",       "example": "2025-02-20", "notes": "YYYY-MM-DD."},
        {"column": "is_winner",       "required": False, "type": "boolean",    "example": "true", "notes": "true/false."},
        {"column": "technical_score", "required": False, "type": "number",     "example": "88.5", "notes": "0–100."},
        {"column": "financial_score", "required": False, "type": "number",     "example": "79.0", "notes": "0–100."},
    ],
    "vendor_relationships": [
        {"column": "vendor_a_id",       "required": True,  "type": "string/int", "example": "REG-2018-00421", "notes": "Vendor A DB ID, registration_number, or exact name."},
        {"column": "vendor_b_id",       "required": True,  "type": "string/int", "example": "REG-2015-00987", "notes": "Vendor B DB ID, registration_number, or exact name."},
        {"column": "relationship_type", "required": True,  "type": "enum",       "example": "shared_director", "notes": "shared_director|shared_address|shared_bank_account|co_bid_history"},
        {"column": "confidence_score",  "required": False, "type": "number",     "example": "0.90", "notes": "0.0 to 1.0."},
        {"column": "first_observed",    "required": False, "type": "date",       "example": "2022-03-01", "notes": "YYYY-MM-DD."},
        {"column": "last_observed",     "required": False, "type": "date",       "example": "2025-01-15", "notes": "YYYY-MM-DD."},
    ],
    "historical_awards": [
        {"column": "tender_no",           "required": False, "type": "string", "example": "AWD-2023-101", "notes": "Historical procurement reference number."},
        {"column": "title",               "required": True,  "type": "string", "example": "Supply of Network Switches", "notes": "Contract title."},
        {"column": "department",          "required": True,  "type": "string", "example": "Ministry of Finance", "notes": "Awarding department/agency."},
        {"column": "category",            "required": False, "type": "enum",   "example": "it_services", "notes": "Procurement category."},
        {"column": "supplier_name",       "required": True,  "type": "string", "example": "Meridian Systems Pte Ltd", "notes": "Awarded vendor name."},
        {"column": "registration_number", "required": False, "type": "string", "example": "UEN-2012-8831A", "notes": "Optional vendor registration number."},
        {"column": "awarded_amt",         "required": True,  "type": "number", "example": "425000", "notes": "Awarded contract amount (> 0)."},
        {"column": "currency",            "required": False, "type": "string", "example": "SGD", "notes": "Currency code."},
        {"column": "award_date",          "required": False, "type": "date",   "example": "2023-08-14", "notes": "Award publication date (YYYY-MM-DD)."},
    ],
    "boq_items": [
        {"column": "tender_id",        "required": True,  "type": "string/int", "example": "TND-9001", "notes": "Tender ID or external ref matching Tenders."},
        {"column": "vendor_id",        "required": True,  "type": "string/int", "example": "V001", "notes": "Vendor registration number, DB ID, or name."},
        {"column": "item_code",        "required": True,  "type": "string", "example": "ITEM-001", "notes": "BOQ line item code."},
        {"column": "item_description", "required": True,  "type": "string", "example": "Portland Cement", "notes": "Specification of BOQ item."},
        {"column": "quantity",         "required": True,  "type": "number", "example": "500", "notes": "Positive quantity."},
        {"column": "unit",             "required": False, "type": "string", "example": "bag", "notes": "Measurement unit (bag, kg, m3, etc.)."},
        {"column": "unit_price",       "required": True,  "type": "number", "example": "385", "notes": "Quoted unit price (> 0)."},
        {"column": "benchmark_price",  "required": False, "type": "number", "example": "380", "notes": "Engineering estimate unit price."},
        {"column": "total_amount",     "required": False, "type": "number", "example": "192500", "notes": "quantity * unit_price (computed if omitted)."},
        {"column": "currency",         "required": False, "type": "string", "example": "INR", "notes": "Currency code (INR, USD, SGD)."},
    ],
}

_TEMPLATE_CSV: dict[str, str] = {
    "tenders": (
        "tender_id,title,department,estimated_value,currency,published_date,deadline,category,description,source_document_url,status\n"
        "TND-2025-001,Highway Phase 3 Rehabilitation,Ministry of Infrastructure,18500000,USD,2025-01-15,2025-03-01,construction,Rehabilitate 120km of arterial highway corridor.,ref://TND-2025-001,open\n"
    ),
    "vendors": (
        "name,registration_number,address,incorporation_date,directors,contact_email\n"
        "Northbridge Civil Works Ltd,REG-DEMO-101,14 Industrial Ave,2012-06-15,\"Alice Rivera, Mark Chen\",bids@northbridge.example\n"
        "Crestline Engineering Corp,REG-DEMO-102,88 Commerce Blvd,2014-03-20,David Patel,tenders@crestline.example\n"
    ),
    "bids": (
        "tender_id,vendor_id,vendor_name,bid_amount,submission_date,is_winner,technical_score,financial_score\n"
        "TND-2025-001,REG-DEMO-101,Northbridge Civil Works Ltd,17800000,2025-02-20,true,88.5,84.0\n"
        "TND-2025-001,REG-DEMO-102,Crestline Engineering Corp,19100000,2025-02-19,false,82.0,76.5\n"
    ),
    "vendor_relationships": (
        "vendor_a_id,vendor_b_id,relationship_type,confidence_score,first_observed,last_observed\n"
        "REG-DEMO-101,REG-DEMO-102,shared_director,0.92,2022-03-01,2025-01-15\n"
    ),
    "historical_awards": (
        "tender_no,title,department,category,supplier_name,registration_number,awarded_amt,currency,award_date\n"
        "AWD-2023-001,Cloud Backup Infrastructure Upgrade,Ministry of Digital Affairs,it_services,Vanguard Cloud Pte Ltd,UEN-2016-4412K,425000,SGD,2023-08-14\n"
    ),
    "boq_items": (
        "tender_id,vendor_id,item_code,item_description,quantity,unit,unit_price,benchmark_price,total_amount,currency\n"
        "TND-9001,V001,ITEM-001,Portland Cement,500,bag,385,380,192500,INR\n"
        "TND-9001,V002,ITEM-001,Portland Cement,500,bag,390,380,195000,INR\n"
        "TND-9001,V002,ITEM-003,Earth Excavation,300,m3,920,450,276000,INR\n"
    ),
}


# ---------------------------------------------------------------------------
# Reference resolution helpers (strict — NO fake stub creation)
# ---------------------------------------------------------------------------

def _resolve_tender_id(raw_ref: Any, db: Session, ext_map: Optional[dict[str, int]] = None) -> Optional[int]:
    if raw_ref is None:
        return None
    s = str(raw_ref).strip()
    if not s:
        return None
    if ext_map and s in ext_map:
        return ext_map[s]
    if s.isdigit():
        tid = int(s)
        if db.query(Tender.id).filter(Tender.id == tid).first():
            return tid
        return None
    matched = (
        db.query(Tender.id)
        .filter(
            (Tender.source_document_url == f"ref://{s}")
            | (Tender.source_document_url == s)
            | (func.lower(Tender.title) == s.lower())
        )
        .first()
    )
    return matched[0] if matched else None


def _resolve_vendor_id(
    raw_ref: Any,
    raw_name: Any,
    db: Session,
    ext_map: Optional[dict[str, int]] = None,
) -> Optional[int]:
    if raw_ref is not None:
        s = str(raw_ref).strip()
        if s:
            if ext_map and s in ext_map:
                return ext_map[s]
            if s.isdigit():
                vid = int(s)
                if db.query(Vendor.id).filter(Vendor.id == vid).first():
                    return vid
                return None
            matched = (
                db.query(Vendor.id)
                .filter(
                    (func.upper(Vendor.registration_number) == s.upper())
                    | (func.lower(Vendor.name) == s.lower())
                )
                .first()
            )
            if matched:
                return matched[0]
    if raw_name is not None:
        n = str(raw_name).strip()
        if n:
            if ext_map and n in ext_map:
                return ext_map[n]
            matched = db.query(Vendor.id).filter(func.lower(Vendor.name) == n.lower()).first()
            if matched:
                return matched[0]
    return None


def _compute_batch_analysis(
    sheet: str,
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
    pass_rate = round((accepted_count / total_rows * 100), 1) if total_rows > 0 else 0.0
    quarantine_rate = round((quarantined_count / total_rows * 100), 1) if total_rows > 0 else 0.0

    analysis: dict[str, Any] = {
        "sheet": sheet,
        "quality_score_pct": pass_rate,
        "pass_rate": pass_rate,
        "quarantine_rate": quarantine_rate,
        "quarantine_reasons": dict(quarantine_reasons.most_common(10)),
        "quarantine_samples": quarantine_samples[:10],
        "records": accepted_records[:100],
    }

    if tender_data.get("ids"):
        vals = tender_data.get("values", [])
        total_val = sum(vals) if vals else 0.0
        analysis["tender_analysis"] = {
            "total_estimated_value": total_val,
            "avg_estimated_value": round(total_val / len(vals), 2) if vals else 0.0,
            "department_breakdown": dict(Counter(tender_data.get("departments", [])).most_common(8)),
            "category_breakdown": dict(Counter(tender_data.get("categories", [])).most_common(8)),
            "ingested_tender_ids": tender_data["ids"],
        }

    if bid_data.get("amounts"):
        amounts = bid_data["amounts"]
        total_amt = sum(amounts)
        analysis["bid_analysis"] = {
            "total_bid_amount": total_amt,
            "avg_bid_amount": round(total_amt / len(amounts), 2),
            "unique_tenders_count": len(bid_data.get("tender_ids", set())),
            "unique_vendors_count": len(bid_data.get("vendor_ids", set())),
            "winning_bids_count": bid_data.get("winners_count", 0),
        }

    if vendor_data.get("new_count", 0) + vendor_data.get("updated_count", 0) > 0:
        analysis["vendor_analysis"] = {
            "new_vendors_registered": vendor_data["new_count"],
            "existing_vendors_updated": vendor_data["updated_count"],
        }

    return analysis


def _ingest_single_sheet(
    df: pd.DataFrame,
    sheet: str,
    filename: str,
    db: Session,
    provenance: str,
    ext_tender_map: dict[str, int],
    ext_vendor_map: dict[str, int],
    created_ids: dict[str, list[int]],
    quarantine_reasons: Counter,
    quarantine_samples: list[dict],
    quarantine_ids: list[int],
    tender_data: dict,
    bid_data: dict,
    vendor_data: dict,
    accepted_records: list[dict],
    job: Optional[IngestJob] = None,
) -> tuple[int, int, int, int, int]:
    """Process one sheet and return (tenders, bids, vendors, rels, quarantined)."""
    acc_t = acc_b = acc_v = acc_r = q_cnt = 0
    seen_titles: set[str] = set()
    seen_bid_keys: set[tuple] = set()
    seen_reg_numbers: set[str] = set()
    seen_rel_pairs: set[tuple[int, int, str]] = set()

    rows = df.to_dict(orient="records")
    total_rows = max(len(rows), 1)

    for idx, raw_row in enumerate(rows):
        row = _sanitize_row_dict(raw_row)

        if sheet == "tenders":
            ext_tid = str(row.get("tender_id") or "").strip()
            result = validate_tender_row(row, seen_titles)
            if not result.ok:
                qr = quarantine_row(db, "tender", row, result.reason, result.reason_detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": reason_str, "detail": result.reason_detail})
                continue

            obj = result.data
            # Idempotent title + ref check in DB
            existing_t = None
            if obj.source_document_url:
                existing_t = db.query(Tender).filter(Tender.source_document_url == obj.source_document_url).first()
            if not existing_t:
                existing_t = db.query(Tender).filter(func.lower(Tender.title) == obj.title.lower()).first()

            if existing_t:
                tender = existing_t
            else:
                tender = Tender(
                    title=obj.title, department=obj.department, estimated_value=obj.estimated_value,
                    currency=obj.currency, published_date=obj.published_date, deadline=obj.deadline,
                    category=obj.category, description=obj.description,
                    source_document_url=obj.source_document_url, status=obj.status, source=provenance,
                )
                db.add(tender)
                db.flush()
                created_ids["tenders"].append(tender.id)

            if ext_tid:
                ext_tender_map[ext_tid] = tender.id
            ext_tender_map[str(idx + 1)] = tender.id
            acc_t += 1
            if obj.estimated_value is not None:
                tender_data["values"].append(float(obj.estimated_value))
            if obj.department:
                tender_data["departments"].append(obj.department)
            if obj.category:
                tender_data["categories"].append(obj.category.value if hasattr(obj.category, "value") else str(obj.category))
            tender_data["ids"].append(tender.id)
            accepted_records.append({"id": tender.id, "title": tender.title, "department": tender.department or "Unspecified", "estimated_value": tender.estimated_value, "status": tender.status.value if hasattr(tender.status, "value") else str(tender.status)})

        elif sheet == "vendors":
            ext_vid = str(row.get("vendor_id") or "").strip()
            result = validate_vendor_row(row, seen_reg_numbers)
            if not result.ok:
                qr = quarantine_row(db, "vendor", row, result.reason, result.reason_detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": reason_str, "detail": result.reason_detail})
                continue

            obj = result.data
            existing = db.query(Vendor).filter(Vendor.registration_number == obj.registration_number).first()
            if existing:
                existing.name = obj.name
                existing.address = obj.address or existing.address
                existing.incorporation_date = obj.incorporation_date or existing.incorporation_date
                if obj.directors:
                    existing.directors = json.dumps(obj.directors)
                existing.contact_email = obj.contact_email or existing.contact_email
                db.flush()
                vendor = existing
                vendor_data["updated_count"] += 1
            else:
                vendor = Vendor(
                    name=obj.name, registration_number=obj.registration_number, address=obj.address,
                    incorporation_date=obj.incorporation_date, directors=json.dumps(obj.directors),
                    contact_email=obj.contact_email, source=provenance,
                )
                db.add(vendor)
                db.flush()
                created_ids["vendors"].append(vendor.id)
                vendor_data["new_count"] += 1

            if ext_vid:
                ext_vendor_map[ext_vid] = vendor.id
            ext_vendor_map[obj.registration_number] = vendor.id
            ext_vendor_map[obj.name] = vendor.id
            ext_vendor_map[str(idx + 1)] = vendor.id
            acc_v += 1
            accepted_records.append({"id": vendor.id, "name": vendor.name, "registration_number": vendor.registration_number})

        elif sheet == "bids":
            resolved_tid = _resolve_tender_id(row.get("tender_id"), db, ext_tender_map)
            resolved_vid = _resolve_vendor_id(
                row.get("vendor_id"),
                row.get("vendor_name") or row.get("supplier_name") or row.get("vendor"),
                db,
                ext_vendor_map,
            )
            if resolved_tid is None or resolved_vid is None:
                missing_parts = []
                if resolved_tid is None:
                    missing_parts.append(f"Unresolvable tender reference ({row.get('tender_id')!r})")
                if resolved_vid is None:
                    missing_parts.append(f"Unresolvable vendor reference ({row.get('vendor_id') or row.get('vendor_name')!r})")
                detail = "; ".join(missing_parts) + ". Import Tenders/Vendors first or fix reference."
                qr = quarantine_row(db, "bid", row, QuarantineReason.SCHEMA_ERROR, detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                quarantine_reasons["unresolved_foreign_key"] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": "unresolved_foreign_key", "detail": detail})
                continue

            row["tender_id"] = resolved_tid
            row["vendor_id"] = resolved_vid
            result = validate_bid_row(row, seen_bid_keys)
            if not result.ok:
                qr = quarantine_row(db, "bid", row, result.reason, result.reason_detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": reason_str, "detail": result.reason_detail})
                continue

            obj = result.data
            existing_bid = db.query(Bid).filter(Bid.tender_id == obj.tender_id, Bid.vendor_id == obj.vendor_id).first()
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
                    tender_id=obj.tender_id, vendor_id=obj.vendor_id, bid_amount=obj.bid_amount,
                    submission_date=obj.submission_date, is_winner=obj.is_winner,
                    technical_score=obj.technical_score, financial_score=obj.financial_score,
                    source=provenance,
                )
                db.add(bid)
                db.flush()
                bid_id = bid.id
                created_ids["bids"].append(bid_id)
            acc_b += 1
            bid_data["amounts"].append(float(obj.bid_amount))
            bid_data["tender_ids"].add(obj.tender_id)
            bid_data["vendor_ids"].add(obj.vendor_id)
            if obj.is_winner:
                bid_data["winners_count"] += 1
            accepted_records.append({"id": bid_id, "tender_id": obj.tender_id, "vendor_id": obj.vendor_id, "bid_amount": obj.bid_amount, "is_winner": obj.is_winner})

        elif sheet == "vendor_relationships":
            va_id = _resolve_vendor_id(row.get("vendor_a_id"), row.get("vendor_a_name"), db, ext_vendor_map)
            vb_id = _resolve_vendor_id(row.get("vendor_b_id"), row.get("vendor_b_name"), db, ext_vendor_map)
            if va_id is None or vb_id is None:
                detail = f"Unresolvable vendor relationship endpoints: vendor_a={row.get('vendor_a_id')!r}, vendor_b={row.get('vendor_b_id')!r}."
                qr = quarantine_row(db, "vendor_relationship", row, QuarantineReason.SCHEMA_ERROR, detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                quarantine_reasons["unresolved_foreign_key"] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": "unresolved_foreign_key", "detail": detail})
                continue

            row["vendor_a_id"] = va_id
            row["vendor_b_id"] = vb_id
            result = validate_relationship_row(row, seen_rel_pairs)
            if not result.ok:
                qr = quarantine_row(db, "vendor_relationship", row, result.reason, result.reason_detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                continue

            rdata = result.data
            existing_rel = db.query(VendorRelationship).filter(
                VendorRelationship.vendor_a_id == rdata["vendor_a_id"],
                VendorRelationship.vendor_b_id == rdata["vendor_b_id"],
                VendorRelationship.relationship_type == rdata["relationship_type"],
            ).first()
            if existing_rel:
                existing_rel.confidence_score = rdata["confidence_score"]
                existing_rel.last_observed = rdata["last_observed"] or existing_rel.last_observed
                db.flush()
            else:
                rel = VendorRelationship(**rdata, source=provenance)
                db.add(rel)
                db.flush()
                created_ids["relationships"].append(rel.id)
            acc_r += 1
            accepted_records.append({"vendor_a_id": rdata["vendor_a_id"], "vendor_b_id": rdata["vendor_b_id"], "relationship_type": rdata["relationship_type"].value})

        elif sheet == "historical_awards":
            result = validate_historical_award_row(row)
            if not result.ok:
                qr = quarantine_row(db, "historical_award", row, result.reason, result.reason_detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": reason_str, "detail": result.reason_detail})
                continue

            adata = result.data
            # Resolve or register vendor only if reg_number or exact name provided
            vendor = None
            if adata["registration_number"]:
                vendor = db.query(Vendor).filter(func.upper(Vendor.registration_number) == adata["registration_number"].upper()).first()
            if not vendor:
                vendor = db.query(Vendor).filter(func.lower(Vendor.name) == adata["supplier_name"].lower()).first()
            if not vendor:
                h = hashlib.sha256(adata["supplier_name"].upper().encode()).hexdigest()[:10].upper()
                reg_num = adata["registration_number"] or f"AWD-VEN-{h}"
                vendor = Vendor(name=adata["supplier_name"], registration_number=reg_num, source=provenance)
                db.add(vendor)
                db.flush()
                created_ids["vendors"].append(vendor.id)
                acc_v += 1

            cat_enum = None
            if adata["category"]:
                try:
                    cat_enum = TenderCategory(adata["category"].lower())
                except ValueError:
                    cat_enum = TenderCategory.OTHER

            doc_ref = f"ref://{adata['tender_no']}" if adata["tender_no"] else None
            tender = None
            if doc_ref:
                tender = db.query(Tender).filter(Tender.source_document_url == doc_ref).first()
            if not tender:
                tender = Tender(
                    title=adata["title"],
                    department=adata["department"],
                    estimated_value=adata["awarded_amt"],
                    currency=adata["currency"],
                    published_date=adata["award_date"],
                    category=cat_enum,
                    status=TenderStatus.AWARDED,
                    source_document_url=doc_ref,
                    source=provenance,
                )
                db.add(tender)
                db.flush()
                created_ids["tenders"].append(tender.id)
                acc_t += 1
                tender_data["ids"].append(tender.id)
                tender_data["values"].append(float(adata["awarded_amt"]))
                tender_data["departments"].append(adata["department"])

            existing_bid = db.query(Bid).filter(Bid.tender_id == tender.id, Bid.vendor_id == vendor.id).first()
            if not existing_bid:
                bid = Bid(
                    tender_id=tender.id,
                    vendor_id=vendor.id,
                    bid_amount=adata["awarded_amt"],
                    submission_date=adata["award_date"],
                    is_winner=True,
                    source=provenance,
                )
                db.add(bid)
                db.flush()
                created_ids["bids"].append(bid.id)
                acc_b += 1

        elif sheet == "boq_items":
            resolved_tid = _resolve_tender_id(row.get("tender_id"), db, ext_tender_map)
            resolved_vid = _resolve_vendor_id(row.get("vendor_id"), row.get("vendor_name"), db, ext_vendor_map)
            if resolved_tid is None or resolved_vid is None:
                detail = f"Unresolvable BOQ reference: tender_id={row.get('tender_id')!r}, vendor_id={row.get('vendor_id')!r}."
                qr = quarantine_row(db, "boq_item", row, QuarantineReason.SCHEMA_ERROR, detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                quarantine_reasons["unresolved_foreign_key"] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": "unresolved_foreign_key", "detail": detail})
                continue

            row["tender_id"] = resolved_tid
            row["vendor_id"] = resolved_vid
            result = validate_boq_row(row)
            if not result.ok:
                qr = quarantine_row(db, "boq_item", row, result.reason, result.reason_detail, filename, idx)
                q_cnt += 1
                quarantine_ids.append(qr.id)
                reason_str = result.reason.value if hasattr(result.reason, "value") else str(result.reason)
                quarantine_reasons[reason_str] += 1
                if len(quarantine_samples) < 15:
                    quarantine_samples.append({"row_index": idx + 1, "reason": reason_str, "detail": result.reason_detail})
                continue

            boq = BoqItem(**result.data, source=provenance)
            db.add(boq)
            db.flush()
            acc_b += 1
            accepted_records.append({"boq_item_id": boq.id, "tender_id": resolved_tid, "vendor_id": resolved_vid, "item_code": boq.item_code})

        if job is not None and (idx % 25 == 0 or idx == total_rows - 1):
            job.processed_rows = idx + 1
            job.progress_pct = round(((idx + 1) / total_rows) * 100.0, 1)
            db.flush()

    return acc_t, acc_b, acc_v, acc_r, q_cnt


def _execute_ingest(
    sheets_to_dfs: list[tuple[str, pd.DataFrame]],
    primary_sheet: str,
    filename: str,
    file_hash: str,
    file_size_bytes: int,
    provenance: str,
    actor: str,
    db: Session,
    job: Optional[IngestJob] = None,
) -> IngestSummary:
    total_rows = sum(len(df) for _, df in sheets_to_dfs)
    batch_id = job.batch_id if job else uuid.uuid4().hex[:16]

    if job is None:
        job = IngestJob(
            batch_id=batch_id,
            filename=filename,
            sheet_type=primary_sheet,
            file_hash=file_hash,
            file_size_bytes=file_size_bytes,
            provenance=provenance,
            status="processing",
            total_rows=total_rows,
            uploaded_by=actor,
        )
        db.add(job)
        db.flush()
    else:
        job.status = "processing"
        job.total_rows = total_rows
        db.flush()

    ext_tender_map: dict[str, int] = {}
    ext_vendor_map: dict[str, int] = {}
    created_ids: dict[str, list[int]] = {"tenders": [], "vendors": [], "bids": [], "relationships": []}
    quarantine_reasons: Counter = Counter()
    quarantine_samples: list[dict] = []
    quarantine_ids: list[int] = []
    tender_data = {"values": [], "departments": [], "categories": [], "ids": []}
    bid_data = {"amounts": [], "tender_ids": set(), "vendor_ids": set(), "winners_count": 0}
    vendor_data = {"new_count": 0, "updated_count": 0}
    accepted_records: list[dict] = []

    tot_t = tot_b = tot_v = tot_r = tot_q = 0
    for s_name, df in sheets_to_dfs:
        t_c, b_c, v_c, r_c, q_c = _ingest_single_sheet(
            df=df, sheet=s_name, filename=filename, db=db, provenance=provenance,
            ext_tender_map=ext_tender_map, ext_vendor_map=ext_vendor_map,
            created_ids=created_ids, quarantine_reasons=quarantine_reasons,
            quarantine_samples=quarantine_samples, quarantine_ids=quarantine_ids,
            tender_data=tender_data, bid_data=bid_data, vendor_data=vendor_data,
            accepted_records=accepted_records, job=job,
        )
        tot_t += t_c
        tot_b += b_c
        tot_v += v_c
        tot_r += r_c
        tot_q += q_c

    accepted_total = tot_t + tot_b + tot_v + tot_r
    analysis = _compute_batch_analysis(
        sheet=primary_sheet, total_rows=total_rows, accepted_count=accepted_total,
        quarantined_count=tot_q, quarantine_reasons=quarantine_reasons,
        quarantine_samples=quarantine_samples, tender_data=tender_data,
        bid_data=bid_data, vendor_data=vendor_data, accepted_records=accepted_records,
    )

    job.status = "completed"
    job.progress_pct = 100.0
    job.processed_rows = total_rows
    job.accepted_tenders = tot_t
    job.accepted_bids = tot_b
    job.accepted_vendors = tot_v
    job.accepted_relationships = tot_r
    job.quarantined_rows = tot_q
    job.ingested_tender_ids = json.dumps(created_ids["tenders"])
    job.ingested_vendor_ids = json.dumps(created_ids["vendors"])
    job.ingested_bid_ids = json.dumps(created_ids["bids"])
    job.ingested_relationship_ids = json.dumps(created_ids["relationships"])
    job.quarantine_ids = json.dumps(quarantine_ids)
    job.summary_json = json.dumps(analysis)
    job.completed_at = datetime.now(timezone.utc)

    activity_entry = ActivityLog(
        actor=actor,
        action=f"upload_{primary_sheet}",
        category="ingestion",
        detail=json.dumps({
            "batch_id": batch_id,
            "source_file": filename,
            "file_hash": file_hash,
            "provenance": provenance,
            "sheet": primary_sheet,
            "total_rows": total_rows,
            "accepted_tenders": tot_t,
            "accepted_bids": tot_b,
            "accepted_vendors": tot_v,
            "accepted_relationships": tot_r,
            "quarantined_rows": tot_q,
            "quarantine_ids": quarantine_ids,
            "analysis": analysis,
        }),
    )
    db.add(activity_entry)
    record_event(
        action="DATA_INGESTED",
        entity_type="ingest_job",
        entity_id=job.id or 0,
        actor=actor,
        detail=f"Ingested '{filename}' ({primary_sheet}, prov={provenance}, sha256:{file_hash[:12]}): +{tot_t}T +{tot_v}V +{tot_b}B +{tot_r}R, {tot_q} quarantined.",
        db=db,
    )
    db.commit()
    db.refresh(activity_entry)

    return IngestSummary(
        source_file=filename,
        total_rows=total_rows,
        accepted_tenders=tot_t,
        accepted_bids=tot_b,
        accepted_vendors=tot_v,
        accepted_relationships=tot_r,
        quarantined_rows=tot_q,
        quarantine_ids=quarantine_ids,
        analysis=analysis,
        activity_id=activity_entry.id,
        batch_id=batch_id,
        file_hash=file_hash,
        provenance=provenance,
        status="completed",
        progress_pct=100.0,
    )


def _run_background_ingest(
    batch_id: str,
    sheets_to_dfs: list[tuple[str, pd.DataFrame]],
    primary_sheet: str,
    filename: str,
    file_hash: str,
    file_size_bytes: int,
    provenance: str,
    actor: str,
) -> None:
    db = SessionLocal()
    try:
        job = db.query(IngestJob).filter(IngestJob.batch_id == batch_id).first()
        _execute_ingest(
            sheets_to_dfs=sheets_to_dfs, primary_sheet=primary_sheet,
            filename=filename, file_hash=file_hash, file_size_bytes=file_size_bytes,
            provenance=provenance, actor=actor, db=db, job=job,
        )
    except Exception as exc:
        logger.exception("Background ingest failed for batch_id=%s", batch_id)
        db.rollback()
        job = db.query(IngestJob).filter(IngestJob.batch_id == batch_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Endpoints: Preview, CSV, Excel, Multi-Sheet, Jobs, Rollback, History
# ---------------------------------------------------------------------------

@router.post("/preview", summary="Preview CSV/Excel columns & rows before importing")
async def preview_upload(
    file: UploadFile = File(...),
    sheet: SheetType = Query("tenders"),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    content, safe_name, kind = await _read_validated_upload(file, ("csv", "excel"))
    file_hash = hashlib.sha256(content).hexdigest()
    existing_job = (
        db.query(IngestJob)
        .filter(IngestJob.file_hash == file_hash, IngestJob.sheet_type == sheet, IngestJob.status == "completed")
        .first()
    )

    sheet_names: list[str] = []
    if kind == "csv":
        df = _dataframe_from_csv(content)
        sheet_names = [sheet]
    else:
        xl = pd.ExcelFile(io.BytesIO(content))
        sheet_names = list(xl.sheet_names)
        if sheet == "multi_sheet":
            df = pd.read_excel(xl, sheet_name=xl.sheet_names[0], dtype=str, keep_default_na=False)
        else:
            df = _dataframe_from_excel(content, sheet)

    cols = [str(c) for c in df.columns]
    expected_cols = [c["column"] for c in _TEMPLATE_SCHEMAS.get(sheet if sheet != "multi_sheet" else "tenders", [])]
    required_cols = [c["column"] for c in _TEMPLATE_SCHEMAS.get(sheet if sheet != "multi_sheet" else "tenders", []) if c["required"]]

    # Auto-suggest case-insensitive / underscore mapping
    suggested_mapping: dict[str, str] = {}
    lower_expected = {c.lower().replace("_", ""): c for c in expected_cols}
    for col in cols:
        norm = col.strip().lower().replace(" ", "").replace("_", "")
        if norm in lower_expected and lower_expected[norm] != col:
            suggested_mapping[col] = lower_expected[norm]

    mapped_set = {suggested_mapping.get(c, c) for c in cols}
    missing_required = [r for r in required_cols if r not in mapped_set]

    sample_rows = [_sanitize_row_dict(r) for r in df.head(10).to_dict(orient="records")]

    return {
        "filename": safe_name,
        "kind": kind,
        "sheet_type": sheet,
        "available_sheets": sheet_names,
        "total_rows": len(df),
        "columns": cols,
        "expected_columns": expected_cols,
        "required_columns": required_cols,
        "missing_required_columns": missing_required,
        "suggested_mapping": suggested_mapping,
        "sample_rows": sample_rows,
        "file_hash": file_hash,
        "already_imported": existing_job is not None,
        "existing_batch_id": existing_job.batch_id if existing_job else None,
    }


def _parse_mapping_param(column_mapping: Optional[str]) -> Optional[dict[str, str]]:
    if not column_mapping:
        return None
    try:
        parsed = json.loads(column_mapping)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        raise HTTPException(status_code=400, detail="column_mapping must be a valid JSON object.")


@router.post("/csv", response_model=IngestSummary, summary="Ingest CSV file")
async def ingest_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    sheet: SheetType = Query("tenders"),
    provenance: str = Query("user_upload"),
    column_mapping: Optional[str] = Form(None),
    idempotent_skip: bool = Query(True),
    async_mode: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    if sheet == "multi_sheet":
        raise HTTPException(status_code=400, detail="multi_sheet is only supported for Excel (.xlsx) files.")

    prov = provenance if provenance in ALLOWED_PROVENANCE else "user_upload"
    mapping = _parse_mapping_param(column_mapping)
    content, safe_name, _ = await _read_validated_upload(file, ("csv",))
    file_hash = hashlib.sha256(content).hexdigest()

    if idempotent_skip:
        existing = (
            db.query(IngestJob)
            .filter(IngestJob.file_hash == file_hash, IngestJob.sheet_type == sheet, IngestJob.status == "completed")
            .first()
        )
        if existing:
            return IngestSummary(
                source_file=existing.filename,
                total_rows=existing.total_rows,
                accepted_tenders=existing.accepted_tenders,
                accepted_bids=existing.accepted_bids,
                accepted_vendors=existing.accepted_vendors,
                accepted_relationships=existing.accepted_relationships,
                quarantined_rows=existing.quarantined_rows,
                quarantine_ids=json.loads(existing.quarantine_ids or "[]"),
                analysis=json.loads(existing.summary_json) if existing.summary_json else None,
                batch_id=existing.batch_id,
                file_hash=existing.file_hash,
                provenance=existing.provenance,
                status="completed",
                progress_pct=100.0,
                duplicate_skipped=True,
            )

    try:
        df = _apply_column_mapping(_dataframe_from_csv(content), mapping)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse CSV: {exc}")

    if async_mode or len(df) > 1000:
        batch_id = uuid.uuid4().hex[:16]
        job = IngestJob(
            batch_id=batch_id, filename=safe_name, sheet_type=sheet, file_hash=file_hash,
            file_size_bytes=len(content), provenance=prov, status="pending",
            total_rows=len(df), uploaded_by=current_user.sub,
        )
        db.add(job)
        db.commit()
        background_tasks.add_task(
            _run_background_ingest, batch_id, [(sheet, df)], sheet,
            safe_name, file_hash, len(content), prov, current_user.sub,
        )
        return IngestSummary(
            source_file=safe_name, total_rows=len(df), batch_id=batch_id,
            file_hash=file_hash, provenance=prov, status="processing", progress_pct=0.0,
        )

    return _execute_ingest(
        sheets_to_dfs=[(sheet, df)], primary_sheet=sheet, filename=safe_name,
        file_hash=file_hash, file_size_bytes=len(content), provenance=prov,
        actor=current_user.sub, db=db,
    )


@router.post("/excel", response_model=IngestSummary, summary="Ingest Excel (.xlsx/.xls) or multi-sheet workbook")
async def ingest_excel(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    sheet: SheetType = Query("tenders"),
    provenance: str = Query("user_upload"),
    column_mapping: Optional[str] = Form(None),
    idempotent_skip: bool = Query(True),
    async_mode: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    prov = provenance if provenance in ALLOWED_PROVENANCE else "user_upload"
    mapping = _parse_mapping_param(column_mapping)
    content, safe_name, _ = await _read_validated_upload(file, ("excel",))
    file_hash = hashlib.sha256(content).hexdigest()

    if idempotent_skip:
        existing = (
            db.query(IngestJob)
            .filter(IngestJob.file_hash == file_hash, IngestJob.sheet_type == sheet, IngestJob.status == "completed")
            .first()
        )
        if existing:
            return IngestSummary(
                source_file=existing.filename,
                total_rows=existing.total_rows,
                accepted_tenders=existing.accepted_tenders,
                accepted_bids=existing.accepted_bids,
                accepted_vendors=existing.accepted_vendors,
                accepted_relationships=existing.accepted_relationships,
                quarantined_rows=existing.quarantined_rows,
                quarantine_ids=json.loads(existing.quarantine_ids or "[]"),
                analysis=json.loads(existing.summary_json) if existing.summary_json else None,
                batch_id=existing.batch_id,
                file_hash=existing.file_hash,
                provenance=existing.provenance,
                status="completed",
                progress_pct=100.0,
                duplicate_skipped=True,
            )

    try:
        xl = pd.ExcelFile(io.BytesIO(content))
        sheets_to_dfs: list[tuple[str, pd.DataFrame]] = []
        if sheet == "multi_sheet":
            order_map = [
                ("vendors", ["vendors", "vendor"]),
                ("tenders", ["tenders", "tender"]),
                ("bids", ["bids", "bid"]),
                ("vendor_relationships", ["vendorrelationships", "vendor_relationships", "relationships"]),
                ("historical_awards", ["historicalawards", "historical_awards"]),
                ("boq_items", ["boqitems", "boq_items", "boq"]),
            ]
            lower_to_actual = {s.strip().lower().replace(" ", "_"): s for s in xl.sheet_names}
            for canonical, aliases in order_map:
                for alias in aliases:
                    if alias in lower_to_actual:
                        df_s = pd.read_excel(xl, sheet_name=lower_to_actual[alias], dtype=str, keep_default_na=False)
                        sheets_to_dfs.append((canonical, df_s))
                        break
            if not sheets_to_dfs:
                df_0 = pd.read_excel(xl, sheet_name=xl.sheet_names[0], dtype=str, keep_default_na=False)
                sheets_to_dfs.append(("tenders", _apply_column_mapping(df_0, mapping)))
        else:
            df = _apply_column_mapping(_dataframe_from_excel(content, sheet), mapping)
            sheets_to_dfs.append((sheet, df))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse Excel file: {exc}")

    total_rows = sum(len(df) for _, df in sheets_to_dfs)
    if async_mode or total_rows > 1000:
        batch_id = uuid.uuid4().hex[:16]
        job = IngestJob(
            batch_id=batch_id, filename=safe_name, sheet_type=sheet, file_hash=file_hash,
            file_size_bytes=len(content), provenance=prov, status="pending",
            total_rows=total_rows, uploaded_by=current_user.sub,
        )
        db.add(job)
        db.commit()
        background_tasks.add_task(
            _run_background_ingest, batch_id, sheets_to_dfs, sheet,
            safe_name, file_hash, len(content), prov, current_user.sub,
        )
        return IngestSummary(
            source_file=safe_name, total_rows=total_rows, batch_id=batch_id,
            file_hash=file_hash, provenance=prov, status="processing", progress_pct=0.0,
        )

    return _execute_ingest(
        sheets_to_dfs=sheets_to_dfs, primary_sheet=sheet, filename=safe_name,
        file_hash=file_hash, file_size_bytes=len(content), provenance=prov,
        actor=current_user.sub, db=db,
    )


@router.get("/jobs/{batch_id}", summary="Check background ingest job progress")
def get_ingest_job(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    job = db.query(IngestJob).filter(IngestJob.batch_id == batch_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Ingest job not found")
    return {
        "batch_id": job.batch_id,
        "filename": job.filename,
        "sheet_type": job.sheet_type,
        "file_hash": job.file_hash,
        "provenance": job.provenance,
        "status": job.status,
        "progress_pct": job.progress_pct,
        "processed_rows": job.processed_rows,
        "total_rows": job.total_rows,
        "accepted_tenders": job.accepted_tenders,
        "accepted_vendors": job.accepted_vendors,
        "accepted_bids": job.accepted_bids,
        "accepted_relationships": job.accepted_relationships,
        "quarantined_rows": job.quarantined_rows,
        "error_message": job.error_message,
        "uploaded_by": job.uploaded_by,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.post("/jobs/{batch_id}/rollback", summary="Rollback records imported by a batch")
def rollback_ingest_job(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
) -> dict[str, Any]:
    job = db.query(IngestJob).filter(IngestJob.batch_id == batch_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Ingest job not found")
    if job.status == "rolled_back":
        return {"ok": True, "message": "Batch already rolled back.", "batch_id": batch_id}

    rel_ids = json.loads(job.ingested_relationship_ids or "[]")
    bid_ids = json.loads(job.ingested_bid_ids or "[]")
    tender_ids = json.loads(job.ingested_tender_ids or "[]")
    vendor_ids = json.loads(job.ingested_vendor_ids or "[]")

    deleted = {"relationships": 0, "bids": 0, "tenders": 0, "vendors": 0}
    if rel_ids:
        deleted["relationships"] = db.query(VendorRelationship).filter(VendorRelationship.id.in_(rel_ids)).delete(synchronize_session=False)
    if bid_ids:
        deleted["bids"] = db.query(Bid).filter(Bid.id.in_(bid_ids)).delete(synchronize_session=False)
    if tender_ids:
        deleted["tenders"] = db.query(Tender).filter(Tender.id.in_(tender_ids)).delete(synchronize_session=False)
    if vendor_ids:
        # Delete only vendors with no remaining bids/relationships
        for vid in vendor_ids:
            has_bids = db.query(Bid.id).filter(Bid.vendor_id == vid).first()
            has_rels = db.query(VendorRelationship.id).filter(
                (VendorRelationship.vendor_a_id == vid) | (VendorRelationship.vendor_b_id == vid)
            ).first()
            if not has_bids and not has_rels:
                deleted["vendors"] += db.query(Vendor).filter(Vendor.id == vid).delete(synchronize_session=False)

    job.status = "rolled_back"
    record_event(
        action="INGEST_ROLLBACK",
        entity_type="ingest_job",
        entity_id=job.id,
        actor=current_user.sub,
        detail=f"Rolled back batch {batch_id} ({job.filename}): deleted {deleted}.",
        db=db,
    )
    db.commit()
    return {"ok": True, "batch_id": batch_id, "deleted": deleted}


@router.get("/history", response_model=list[IngestHistoryItem])
def get_ingest_history(
    sheet: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    q = db.query(IngestJob)
    if sheet and sheet != "all":
        q = q.filter(IngestJob.sheet_type == sheet)
    jobs = q.order_by(IngestJob.id.desc()).limit(limit).all()

    if jobs:
        return [
            IngestHistoryItem(
                id=j.id,
                batch_id=j.batch_id,
                source_file=j.filename,
                sheet=j.sheet_type,
                file_hash=j.file_hash,
                provenance=j.provenance,
                status=j.status,
                progress_pct=j.progress_pct,
                total_rows=j.total_rows,
                accepted_tenders=j.accepted_tenders,
                accepted_bids=j.accepted_bids,
                accepted_vendors=j.accepted_vendors,
                accepted_relationships=j.accepted_relationships,
                quarantined_rows=j.quarantined_rows,
                quarantine_ids=json.loads(j.quarantine_ids or "[]"),
                analysis=json.loads(j.summary_json) if j.summary_json else None,
                created_at=j.created_at.isoformat() if j.created_at else "",
                actor=j.uploaded_by,
            )
            for j in jobs
        ]

    # Fallback to ActivityLog if only legacy rows exist
    rows = (
        db.query(ActivityLog)
        .filter((ActivityLog.category == "ingestion") | (ActivityLog.action.like("upload_%")))
        .order_by(ActivityLog.id.desc())
        .limit(limit)
        .all()
    )
    out: list[IngestHistoryItem] = []
    for r in rows:
        try:
            detail = json.loads(r.detail) if r.detail else {}
        except Exception:
            detail = {}
        sh = detail.get("sheet", r.action.replace("upload_", ""))
        if sheet and sheet != "all" and sh != sheet:
            continue
        out.append(IngestHistoryItem(
            id=r.id,
            batch_id=detail.get("batch_id"),
            source_file=detail.get("source_file", "Unknown"),
            sheet=sh,
            file_hash=detail.get("file_hash"),
            provenance=detail.get("provenance", "user_upload"),
            total_rows=detail.get("total_rows", 0),
            accepted_tenders=detail.get("accepted_tenders", 0),
            accepted_bids=detail.get("accepted_bids", 0),
            accepted_vendors=detail.get("accepted_vendors", 0),
            accepted_relationships=detail.get("accepted_relationships", 0),
            quarantined_rows=detail.get("quarantined_rows", 0),
            quarantine_ids=detail.get("quarantine_ids", []),
            analysis=detail.get("analysis"),
            created_at=r.created_at.isoformat() if r.created_at else "",
            actor=r.actor or "system",
        ))
    return out


@router.get("/stats", response_model=IngestStatsResponse)
def get_ingest_stats(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    jobs = db.query(IngestJob).filter(IngestJob.status != "rolled_back").order_by(IngestJob.id.desc()).all()
    total_rows = sum(j.total_rows for j in jobs)
    acc_t = sum(j.accepted_tenders for j in jobs)
    acc_b = sum(j.accepted_bids for j in jobs)
    acc_v = sum(j.accepted_vendors for j in jobs)
    acc_r = sum(j.accepted_relationships for j in jobs)
    quar = sum(j.quarantined_rows for j in jobs)
    acc_all = acc_t + acc_b + acc_v + acc_r
    pct = round((acc_all / total_rows * 100), 1) if total_rows > 0 else 100.0
    last_at = jobs[0].created_at.isoformat() if jobs and jobs[0].created_at else None

    return IngestStatsResponse(
        total_uploads=len(jobs),
        cumulative_rows=total_rows,
        accepted_tenders=acc_t,
        accepted_bids=acc_b,
        accepted_vendors=acc_v,
        total_quarantined=quar,
        overall_quality_pct=pct,
        last_upload_at=last_at,
    )


@router.delete("/history/{entry_id}")
def delete_ingest_history_item(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    job = db.query(IngestJob).filter(IngestJob.id == entry_id).first()
    if job:
        db.delete(job)
        db.commit()
        return {"ok": True, "message": f"Deleted upload job #{entry_id}"}
    entry = db.query(ActivityLog).filter(ActivityLog.id == entry_id, ActivityLog.category == "ingestion").first()
    if entry:
        db.delete(entry)
        db.commit()
        return {"ok": True, "message": f"Deleted log entry #{entry_id}"}
    raise HTTPException(status_code=404, detail="History entry not found")


@router.post("/clear-history")
def clear_ingest_history(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    db.query(IngestJob).delete(synchronize_session=False)
    db.query(ActivityLog).filter(
        (ActivityLog.category == "ingestion") | (ActivityLog.action.like("upload_%"))
    ).delete(synchronize_session=False)
    db.commit()
    return {"ok": True, "message": "Ingestion history cleared successfully"}


# ---------------------------------------------------------------------------
# Templates (CSV & Excel) & Demo Files
# ---------------------------------------------------------------------------

def _build_multi_sheet_template_xlsx() -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    sheet_map = [
        ("Tenders", "tenders"),
        ("Vendors", "vendors"),
        ("Bids", "bids"),
        ("VendorRelationships", "vendor_relationships"),
        ("HistoricalAwards", "historical_awards"),
    ]
    for tab_name, key in sheet_map:
        ws = wb.create_sheet(title=tab_name)
        df = pd.read_csv(io.StringIO(_TEMPLATE_CSV[key]))
        ws.append(list(df.columns))
        for row in df.itertuples(index=False, name=None):
            ws.append(list(row))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/templates/{sheet_type}", summary="Download CSV or Excel template")
def download_template(
    sheet_type: str,
    format: str = Query("csv", description="csv | xlsx"),
    current_user: TokenPayload = Depends(get_current_user),
):
    valid = list(_TEMPLATE_CSV.keys()) + ["multi_sheet"]
    if sheet_type not in valid:
        raise HTTPException(status_code=400, detail=f"Unknown sheet type '{sheet_type}'. Valid: {valid}")

    if sheet_type == "multi_sheet" or format.lower() == "xlsx":
        if sheet_type == "multi_sheet":
            xlsx_bytes = _build_multi_sheet_template_xlsx()
            fname = "TenderGuard_Procurement_Template.xlsx"
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = sheet_type
            df = pd.read_csv(io.StringIO(_TEMPLATE_CSV[sheet_type]))
            ws.append(list(df.columns))
            for row in df.itertuples(index=False, name=None):
                ws.append(list(row))
            buf = io.BytesIO()
            wb.save(buf)
            xlsx_bytes = buf.getvalue()
            fname = f"tenderguard_{sheet_type}_template.xlsx"
        return Response(
            content=xlsx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{fname}"', "Cache-Control": "no-cache"},
        )

    csv_content = _TEMPLATE_CSV[sheet_type]
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="tenderguard_{sheet_type}_template.csv"',
            "Cache-Control": "no-cache",
        },
    )


@router.get("/schema/{sheet_type}", summary="Return column schema documentation")
def get_sheet_schema(
    sheet_type: str,
    current_user: TokenPayload = Depends(get_current_user),
):
    valid = list(_TEMPLATE_SCHEMAS.keys())
    if sheet_type not in valid:
        raise HTTPException(status_code=400, detail=f"Unknown sheet type '{sheet_type}'. Valid: {valid}")
    return {
        "sheet_type": sheet_type,
        "columns": _TEMPLATE_SCHEMAS[sheet_type],
        "download_template_url": f"/api/v1/ingest/templates/{sheet_type}",
        "supported_formats": ["csv", "xlsx", "xls"],
        "max_file_size_mb": MAX_FILE_SIZE_BYTES // (1024 * 1024),
        "notes": (
            "Date fields must be in YYYY-MM-DD format. "
            "Boolean fields accept true/false, 1/0, yes/no. "
            "Rows with unresolved tender/vendor references or invalid fields are quarantined."
        ),
    }


@router.get("/schemas", summary="Return all sheet schema documentation")
def get_all_schemas(current_user: TokenPayload = Depends(get_current_user)):
    return {
        st: {"columns": cols, "download_template_url": f"/api/v1/ingest/templates/{st}"}
        for st, cols in _TEMPLATE_SCHEMAS.items()
    }


@router.get("/demo-files", summary="List downloadable sample_data/demo files")
def list_demo_files(current_user: TokenPayload = Depends(get_current_user)) -> dict[str, Any]:
    demo_dir = SAMPLE_DATA_DIR / "demo"
    if not demo_dir.exists():
        return {"files": []}
    files = []
    for p in sorted(demo_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in (".xlsx", ".pdf", ".json", ".csv"):
            files.append({
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "kind": p.suffix.lstrip(".").lower(),
                "download_url": f"/api/v1/ingest/demo-files/{p.name}",
            })
    return {"files": files}


@router.get("/demo-files/{filename}", summary="Download a sample_data/demo file")
def download_demo_file(
    filename: str,
    current_user: TokenPayload = Depends(get_current_user),
):
    safe = _sanitize_filename(filename)
    demo_dir = (SAMPLE_DATA_DIR / "demo").resolve()
    target = (demo_dir / safe).resolve()
    if not str(target).startswith(str(demo_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Demo file not found")
    media = (
        "application/pdf" if target.suffix.lower() == ".pdf"
        else "application/json" if target.suffix.lower() == ".json"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        content=target.read_bytes(),
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{safe}"', "Cache-Control": "no-cache"},
    )
