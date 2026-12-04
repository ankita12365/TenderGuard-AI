"""
PDF ingestion endpoint.

POST /api/v1/ingest/pdf

Accepts a PDF upload, extracts text (pdfplumber → PyMuPDF → Tesseract OCR),
creates a Tender record with the raw extracted text stored alongside it,
and writes an audit log entry.

The caller can optionally supply form fields to pre-populate the Tender row:
  - title (required)
  - department
  - estimated_value
  - currency
  - published_date  (ISO-8601 string)
  - deadline        (ISO-8601 string)
  - category
  - status
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.tender import Tender, TenderStatus, TenderCategory
from app.schemas.tender import TenderRead
from app.services.pdf_extractor import extract_text
from app.services.nlp import nlp_service

logger = logging.getLogger(__name__)
router = APIRouter()


def _parse_optional_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


@router.post(
    "/pdf",
    response_model=TenderRead,
    status_code=201,
    summary="Ingest a PDF tender document",
)
async def ingest_pdf(
    file:            UploadFile        = File(..., description="PDF tender document"),
    title:           str               = Form(..., min_length=1, max_length=500),
    department:      Optional[str]     = Form(None),
    estimated_value: Optional[float]   = Form(None),
    currency:        str               = Form("USD"),
    published_date:  Optional[str]     = Form(None, description="ISO-8601 date"),
    deadline:        Optional[str]     = Form(None, description="ISO-8601 date"),
    category:        Optional[str]     = Form(None),
    status:          str               = Form("open"),
    db:              Session           = Depends(get_db),
):
    """
    Upload a PDF and create a Tender record.

    Text extraction priority:
    1. **pdfplumber** — handles most digital PDFs.
    2. **PyMuPDF**    — fallback for unusual PDF variants.
    3. **Tesseract**  — OCR fallback for scanned image PDFs.

    The raw extracted text is stored in `extracted_text` and the method
    used is stored in `extraction_method` on the Tender record.
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Uploaded file must be a PDF")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty")

    # ── Extract text ──────────────────────────────────────────────────────
    result = extract_text(content)
    if result.error and not result.text:
        logger.warning("PDF extraction yielded no text: %s", result.error)

    # ── Validate / coerce form fields ─────────────────────────────────────
    if estimated_value is not None and estimated_value < 0:
        raise HTTPException(status_code=422, detail="estimated_value must be non-negative")

    parsed_published = _parse_optional_date(published_date)
    parsed_deadline  = _parse_optional_date(deadline)

    if parsed_published and parsed_deadline and parsed_deadline < parsed_published:
        raise HTTPException(
            status_code=422,
            detail="deadline must not be before published_date",
        )

    try:
        tender_status   = TenderStatus(status.lower())
    except ValueError:
        tender_status   = TenderStatus.OPEN

    tender_category: Optional[TenderCategory] = None
    if category:
        try:
            tender_category = TenderCategory(category.lower())
        except ValueError:
            tender_category = None

    # ── Persist ───────────────────────────────────────────────────────────
    tender = Tender(
        title               = title,
        department          = department,
        estimated_value     = estimated_value,
        currency            = currency,
        published_date      = parsed_published,
        deadline            = parsed_deadline,
        category            = tender_category,
        status              = tender_status,
        source_document_url = file.filename,
        extracted_text      = result.text or None,
        extraction_method   = result.method,
    )
    db.add(tender)
    db.flush()

    # Run NLP on extracted PDF text
    nlp_text = result.text or ""
    if nlp_text.strip():
        try:
            nlp_result = nlp_service.extract(nlp_text)
            tender.nlp_result  = nlp_result.to_json()
            tender.nlp_summary = nlp_result.summary
        except Exception:
            logger.exception("NLP extraction failed for PDF tender_id=%s — skipping.", tender.id)

    db.commit()
    db.refresh(tender)

    logger.info(
        "PDF ingested: tender_id=%d method=%s pages=%d chars=%d",
        tender.id, result.method, result.pages, len(result.text),
    )
    return tender


@router.get(
    "/pdf/{tender_id}/text",
    summary="Retrieve extracted text for a PDF-ingested tender",
)
def get_extracted_text(tender_id: int, db: Session = Depends(get_db)):
    """Return the raw extracted text stored against a tender."""
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return {
        "tender_id":         tender.id,
        "extraction_method": tender.extraction_method,
        "text":              tender.extracted_text,
    }
