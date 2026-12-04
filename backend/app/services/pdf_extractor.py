"""
PDF text extraction pipeline.

Strategy (in priority order):
  1. pdfplumber  — best for text-based PDFs; preserves layout well.
  2. PyMuPDF     — faster fallback; handles more corrupt/unusual PDFs.
  3. Tesseract   — OCR fallback for scanned (image-only) PDFs.
     Each page is rendered to a PIL image at 200 DPI and fed to pytesseract.

Returns an ExtractionResult with the full text and the method used.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# Lazy imports so the app starts even if a lib isn't installed yet.
# Docker image will always have all three, but local dev may not.


@dataclass
class ExtractionResult:
    text:   str
    method: str          # "pdfplumber" | "pymupdf" | "tesseract" | "empty"
    pages:  int = 0
    error:  Optional[str] = None


def _try_pdfplumber(data: bytes) -> Optional[ExtractionResult]:
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages  = len(pdf.pages)
            chunks = []
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    chunks.append(t)
            text = "\n\n".join(chunks).strip()

        if text:
            return ExtractionResult(text=text, method="pdfplumber", pages=pages)
        return None  # no text extracted — try next method
    except Exception as exc:
        logger.debug("pdfplumber failed: %s", exc)
        return None


def _try_pymupdf(data: bytes) -> Optional[ExtractionResult]:
    try:
        import fitz  # PyMuPDF  # type: ignore

        doc    = fitz.open(stream=data, filetype="pdf")
        pages  = doc.page_count
        chunks = []
        for page in doc:
            t = page.get_text()
            if t and t.strip():
                chunks.append(t.strip())
        doc.close()

        text = "\n\n".join(chunks).strip()
        if text:
            return ExtractionResult(text=text, method="pymupdf", pages=pages)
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

        doc    = fitz.open(stream=data, filetype="pdf")
        pages  = doc.page_count
        chunks = []

        for page in doc:
            # Render at 200 DPI for decent OCR accuracy
            mat  = fitz.Matrix(200 / 72, 200 / 72)
            pix  = page.get_pixmap(matrix=mat)
            img  = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            text = pytesseract.image_to_string(img, lang="eng")
            if text and text.strip():
                chunks.append(text.strip())

        doc.close()
        text = "\n\n".join(chunks).strip()
        if text:
            return ExtractionResult(text=text, method="tesseract", pages=pages)
        return ExtractionResult(text="", method="tesseract", pages=pages,
                                error="OCR produced no text")
    except Exception as exc:
        logger.warning("tesseract OCR failed: %s", exc)
        return ExtractionResult(text="", method="tesseract", error=str(exc))


def extract_text(data: bytes) -> ExtractionResult:
    """
    Try each extraction method in sequence and return the first that yields text.

    pdfplumber → PyMuPDF → Tesseract OCR
    """
    if not data:
        return ExtractionResult(text="", method="empty", error="Empty file")

    result = _try_pdfplumber(data)
    if result:
        logger.info("PDF extracted via pdfplumber (%d pages, %d chars)",
                    result.pages, len(result.text))
        return result

    result = _try_pymupdf(data)
    if result:
        logger.info("PDF extracted via pymupdf (%d pages, %d chars)",
                    result.pages, len(result.text))
        return result

    logger.info("Text-based extraction yielded no content — falling back to OCR")
    result = _try_tesseract(data)
    if result:
        logger.info("PDF extracted via tesseract (%d pages, %d chars)",
                    result.pages, len(result.text))
    return result or ExtractionResult(text="", method="empty", error="All methods failed")
