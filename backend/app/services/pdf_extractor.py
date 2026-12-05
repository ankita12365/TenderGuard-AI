"""
PDF text extraction & field-level provenance pipeline.

Strategy (in priority order):
  1. pdfplumber  — best for text-based PDFs; preserves layout well.
  2. PyMuPDF     — faster fallback; handles more corrupt/unusual PDFs.
  3. Tesseract   — OCR fallback for scanned (image-only) PDFs.

Tracks per-page text so downstream preview/import can surface field-level
confidence scores, original source text snippets, and page references.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    text:       str
    method:     str          # "pdfplumber" | "pymupdf" | "tesseract" | "empty"
    pages:      int = 0
    error:      Optional[str] = None
    page_texts: list[dict[str, Any]] = field(default_factory=list)  # [{"page": 1, "text": "..."}]


def _try_pdfplumber(data: bytes) -> Optional[ExtractionResult]:
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = len(pdf.pages)
            chunks = []
            page_texts = []
            for idx, page in enumerate(pdf.pages, 1):
                t = (page.extract_text() or "").strip()
                if t:
                    chunks.append(t)
                    page_texts.append({"page": idx, "text": t})
            text = "\n\n".join(chunks).strip()

        if text:
            return ExtractionResult(text=text, method="pdfplumber", pages=pages, page_texts=page_texts)
        return None
    except Exception as exc:
        logger.debug("pdfplumber failed: %s", exc)
        return None


def _try_pymupdf(data: bytes) -> Optional[ExtractionResult]:
    try:
        import fitz  # PyMuPDF  # type: ignore

        doc = fitz.open(stream=data, filetype="pdf")
        pages = doc.page_count
        chunks = []
        page_texts = []
        for idx, page in enumerate(doc, 1):
            t = (page.get_text() or "").strip()
            if t:
                chunks.append(t)
                page_texts.append({"page": idx, "text": t})
        doc.close()

        text = "\n\n".join(chunks).strip()
        if text:
            return ExtractionResult(text=text, method="pymupdf", pages=pages, page_texts=page_texts)
        return None
    except Exception as exc:
        logger.debug("pymupdf failed: %s", exc)
        return None


def _try_tesseract(data: bytes) -> Optional[ExtractionResult]:
    """Render each PDF page to an image and run OCR."""
    try:
        import fitz          # type: ignore
        import pytesseract   # type: ignore
        from PIL import Image  # type: ignore

        doc = fitz.open(stream=data, filetype="pdf")
        pages = doc.page_count
        chunks = []
        page_texts = []

        for idx, page in enumerate(doc, 1):
            mat = fitz.Matrix(200 / 72, 200 / 72)
            pix = page.get_pixmap(matrix=mat)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            text = (pytesseract.image_to_string(img, lang="eng") or "").strip()
            if text:
                chunks.append(text)
                page_texts.append({"page": idx, "text": text})

        doc.close()
        text = "\n\n".join(chunks).strip()
        if text:
            return ExtractionResult(text=text, method="tesseract", pages=pages, page_texts=page_texts)
        return ExtractionResult(text="", method="tesseract", pages=pages, error="OCR produced no text")
    except Exception as exc:
        logger.warning("tesseract OCR failed: %s", exc)
        return ExtractionResult(text="", method="tesseract", error=str(exc))


def extract_text(data: bytes) -> ExtractionResult:
    """
    Try each extraction method in sequence and return the first that yields text.
    pdfplumber -> PyMuPDF -> Tesseract OCR
    """
    if not data:
        return ExtractionResult(text="", method="empty", error="Empty file")

    result = _try_pdfplumber(data)
    if result:
        return result

    result = _try_pymupdf(data)
    if result:
        return result

    result = _try_tesseract(data)
    if result and result.text:
        return result

    if result:
        return result
    return ExtractionResult(text="", method="empty", error="All PDF extraction methods yielded empty text")


def _find_page_and_snippet(snippet_needle: str, page_texts: list[dict[str, Any]], full_text: str) -> tuple[int, str]:
    """Locate the 1-based page number and surrounding context line for an extracted value."""
    needle_low = snippet_needle.lower().strip()
    if needle_low:
        for pt in page_texts:
            lines = pt["text"].splitlines()
            for line in lines:
                if needle_low in line.lower():
                    return pt["page"], line.strip()[:220]
        for line in full_text.splitlines():
            if needle_low in line.lower():
                return 1, line.strip()[:220]
    first_line = next((ln.strip() for ln in full_text.splitlines() if ln.strip()), "")
    return 1, first_line[:220]


def extract_structured_fields(result: ExtractionResult, nlp_result: Any) -> list[dict[str, Any]]:
    """
    Produce field-level extracted suggestions with confidence (0.0–1.0),
    original source text snippet, and 1-based page reference for manual confirmation.
    """
    method_factor = 0.92 if result.method == "pdfplumber" else 0.88 if result.method == "pymupdf" else 0.72
    text = result.text or ""
    pages = result.page_texts or ([{"page": 1, "text": text}] if text else [])
    fields: list[dict[str, Any]] = []

    # 1. Title candidate (first non-trivial heading line or Title: label)
    title_val = ""
    title_conf = 0.0
    m_title = re.search(r"(?im)^(?:tender\s+title|title|subject|project)\s*[:\-]\s*(.+)$", text)
    if m_title:
        title_val = m_title.group(1).strip()[:300]
        title_conf = round(0.95 * method_factor, 2)
    else:
        for ln in text.splitlines():
            s = ln.strip()
            if len(s) >= 12 and not s.lower().startswith(("page ", "ref", "date")):
                title_val = s[:300]
                title_conf = round(0.75 * method_factor, 2)
                break
    p, snip = _find_page_and_snippet(title_val, pages, text)
    fields.append({
        "field": "title",
        "value": title_val or None,
        "confidence": title_conf,
        "source_text": snip,
        "page": p,
    })

    # 2. Department
    depts = getattr(nlp_result, "departments", []) or []
    dept_val = depts[0] if depts else None
    dept_conf = round((0.90 if dept_val else 0.0) * method_factor, 2)
    p, snip = _find_page_and_snippet(dept_val or "", pages, text)
    fields.append({
        "field": "department",
        "value": dept_val,
        "confidence": dept_conf,
        "source_text": snip if dept_val else "",
        "page": p if dept_val else None,
    })

    # 3. Estimated value & currency
    amounts = getattr(nlp_result, "amounts", []) or []
    est_raw = amounts[0] if amounts else None
    est_num: Optional[float] = None
    currency_val = "USD"
    if est_raw:
        m_cur = re.search(r"\b(USD|SGD|KES|EUR|GBP|INR)\b", est_raw, re.I)
        if m_cur:
            currency_val = m_cur.group(1).upper()
        elif "$" in est_raw:
            currency_val = "USD"
        m_num = re.search(r"([\d,]+(?:\.\d+)?)", est_raw)
        if m_num:
            try:
                val = float(m_num.group(1).replace(",", ""))
                if re.search(r"\bmillion\b|\bM\b", est_raw, re.I):
                    val *= 1_000_000
                elif re.search(r"\bthousand\b|\bK\b", est_raw, re.I):
                    val *= 1_000
                est_num = val
            except ValueError:
                est_num = None
    p, snip = _find_page_and_snippet(est_raw or "", pages, text)
    fields.append({
        "field": "estimated_value",
        "value": est_num,
        "confidence": round((0.88 if est_num else 0.0) * method_factor, 2),
        "source_text": snip if est_raw else "",
        "page": p if est_raw else None,
    })
    fields.append({
        "field": "currency",
        "value": currency_val,
        "confidence": round((0.85 if est_raw else 0.50) * method_factor, 2),
        "source_text": snip if est_raw else "",
        "page": p if est_raw else None,
    })

    # 4. Dates (published_date / deadline)
    dates = getattr(nlp_result, "dates", []) or []
    pub_raw = dates[0] if len(dates) >= 1 else None
    dl_raw = dates[1] if len(dates) >= 2 else None
    for fname, raw_d in (("published_date", pub_raw), ("deadline", dl_raw)):
        p_d, snip_d = _find_page_and_snippet(raw_d or "", pages, text)
        fields.append({
            "field": fname,
            "value": raw_d,
            "confidence": round((0.82 if raw_d else 0.0) * method_factor, 2),
            "source_text": snip_d if raw_d else "",
            "page": p_d if raw_d else None,
        })

    # 5. Vendors mentioned
    vendors = getattr(nlp_result, "vendor_names", []) or []
    p_v, snip_v = _find_page_and_snippet(vendors[0] if vendors else "", pages, text)
    fields.append({
        "field": "vendors_mentioned",
        "value": vendors[:10],
        "confidence": round((0.80 if vendors else 0.0) * method_factor, 2),
        "source_text": snip_v if vendors else "",
        "page": p_v if vendors else None,
    })

    return fields
