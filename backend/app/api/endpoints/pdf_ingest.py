"""
PDF ingestion endpoints (with preview-before-commit, field confidence,
source text snippets, page references, and OCR fallback).

POST /api/v1/ingest/pdf/preview   — extract text + fields with confidence & page refs
POST /api/v1/ingest/pdf           — confirm and persist PDF-extracted Tender
GET  /api/v1/ingest/pdf/{id}/text — retrieve stored extracted text
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.models.activity_log import ActivityLog
from app.models.tender import Tender, TenderCategory, TenderStatus
from app.schemas.tender import TenderRead
from app.services.audit import record_event
from app.services.nlp import nlp_service
from app.services.pdf_extractor import extract_structured_fields, extract_text

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_PDF_BYTES = 25 * 1024 * 1024  # 25 MB


def _sanitize_pdf_filename(name: Optional[str]) -> str:
    if not name:
        return "document.pdf"
    clean = os.path.basename(name.replace("\\", "/"))
    clean = re.sub(r"[^\w\.\-\_]", "_", clean)
    return clean[:128]


async def _read_validated_pdf(file: UploadFile) -> tuple[bytes, str]:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Uploaded file must be a .pdf document.")

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_PDF_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="PDF exceeds maximum allowed size of 25 MB.",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")
    if not content.lstrip().startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF file header (magic bytes check failed).")

    return content, _sanitize_pdf_filename(file.filename)


def _parse_optional_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            continue
    return None


@router.post("/pdf/preview", summary="Extract PDF text & field candidates before committing")
async def preview_pdf(
    file: UploadFile = File(..., description="PDF tender document"),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Runs PDF extraction + spaCy NLP without writing to the database.
    Returns field-level confidence, original source text, and page references
    for manual confirmation prior to commit.
    """
    content, safe_name = await _read_validated_pdf(file)
    file_hash = hashlib.sha256(content).hexdigest()
    result = extract_text(content)
    nlp_res = nlp_service.extract(result.text or "")
    fields = extract_structured_fields(result, nlp_res)

    return {
        "filename": safe_name,
        "file_hash": file_hash,
        "file_size_bytes": len(content),
        "extraction_method": result.method,
        "pages": result.pages,
        "error": result.error,
        "fields": fields,
        "nlp_summary": nlp_res.summary,
        "text_preview": (result.text or "")[:3000],
        "page_texts": [{"page": pt["page"], "text": pt["text"][:1500]} for pt in result.page_texts[:10]],
        "requires_manual_confirmation": True,
    }


@router.post(
    "/pdf",
    response_model=TenderRead,
    status_code=201,
    summary="Ingest and confirm a PDF tender document",
)
async def ingest_pdf(
    file:            UploadFile      = File(..., description="PDF tender document"),
    title:           str             = Form(..., min_length=1, max_length=500),
    department:      Optional[str]   = Form(None),
    estimated_value: Optional[float] = Form(None),
    currency:        str             = Form("USD"),
    published_date:  Optional[str]   = Form(None),
    deadline:        Optional[str]   = Form(None),
    category:        Optional[str]   = Form(None),
    status_val:      str             = Form("open", alias="status"),
    provenance:      str             = Form("user_upload"),
    confirmed:       bool            = Form(True),
    db:              Session         = Depends(get_db),
    current_user:    TokenPayload    = Depends(get_current_user),
):
    """Upload a PDF, extract text + NLP metadata, and persist the confirmed Tender record."""
    if not confirmed:
        raise HTTPException(
            status_code=400,
            detail="Manual confirmation is required before committing PDF-extracted data. Use /ingest/pdf/preview first.",
        )

    content, safe_name = await _read_validated_pdf(file)
    file_hash = hashlib.sha256(content).hexdigest()
    result = extract_text(content)

    if estimated_value is not None and estimated_value < 0:
        raise HTTPException(status_code=422, detail="estimated_value must be non-negative")

    parsed_published = _parse_optional_date(published_date)
    parsed_deadline  = _parse_optional_date(deadline)

    if parsed_published and parsed_deadline and parsed_deadline < parsed_published:
        raise HTTPException(status_code=422, detail="deadline must not be before published_date")

    try:
        tender_status = TenderStatus(status_val.lower())
    except ValueError:
        tender_status = TenderStatus.OPEN

    tender_category: Optional[TenderCategory] = None
    if category:
        try:
            tender_category = TenderCategory(category.lower())
        except ValueError:
            tender_category = None

    allowed_prov = {"user_upload", "public_dataset", "verified", "synthetic"}
    prov = provenance if provenance in allowed_prov else "user_upload"

    tender = Tender(
        title               = title.strip(),
        department          = department.strip() if department else None,
        estimated_value     = estimated_value,
        currency            = currency.strip()[:10] or "USD",
        published_date      = parsed_published,
        deadline            = parsed_deadline,
        category            = tender_category,
        status              = tender_status,
        source              = prov,
        source_document_url = f"pdf://{safe_name}",
        extracted_text      = result.text or None,
        extraction_method   = result.method,
    )
    db.add(tender)
    db.flush()

    nlp_text = result.text or ""
    fields_extracted = []
    if nlp_text.strip():
        try:
            nlp_result = nlp_service.extract(nlp_text)
            fields_extracted = extract_structured_fields(result, nlp_result)
            tender.nlp_result  = json.dumps({
                **nlp_result.to_dict(),
                "fields": fields_extracted,
                "pages": result.pages,
                "file_hash": file_hash,
            })
            tender.nlp_summary = nlp_result.summary
        except Exception:
            logger.exception("NLP extraction failed for PDF tender_id=%s — skipping.", tender.id)

    db.add(ActivityLog(
        actor=current_user.sub,
        action="upload_pdf",
        category="ingestion",
        detail=json.dumps({
            "source_file": safe_name,
            "file_hash": file_hash,
            "tender_id": tender.id,
            "method": result.method,
            "pages": result.pages,
            "provenance": prov,
        }),
    ))
    record_event(
        action="PDF_INGESTED",
        entity_type="tender",
        entity_id=tender.id,
        actor=current_user.sub,
        detail=f"PDF '{safe_name}' (sha256:{file_hash[:12]}, method={result.method}, pages={result.pages}) committed.",
        db=db,
    )
    db.commit()
    db.refresh(tender)
    return tender


@router.get("/pdf/{tender_id}/text", summary="Retrieve extracted text for a PDF-ingested tender")
def get_extracted_text(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return {
        "tender_id":         tender.id,
        "extraction_method": tender.extraction_method,
        "text":              tender.extracted_text,
        "nlp_result":        json.loads(tender.nlp_result) if tender.nlp_result else None,
    }
