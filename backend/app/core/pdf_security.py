"""
PDF Processing Security Controls

SECURITY: Protects against malicious PDF attacks including:
- Infinite loops in PDF parsing
- Memory exhaustion from large PDFs
- OCR timeout attacks
- Malformed PDF exploits
- Resource exhaustion
"""
from __future__ import annotations

import io
import logging
import signal
from contextlib import contextmanager
from dataclasses import dataclass
from typing import BinaryIO, Optional, Callable, Any

from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


@dataclass
class PDFSecurityLimits:
    """Security limits for PDF processing."""
    
    # File size limits
    max_pdf_size_mb: int = 50
    max_pdf_size_bytes: int = 50 * 1024 * 1024
    
    # PDF structure limits
    max_pages: int = 500  # Maximum pages in PDF
    max_page_size_mb: int = 10  # Maximum size per page
    
    # OCR limits
    ocr_timeout_seconds: int = 30  # Timeout per page for OCR
    max_ocr_pages: int = 100  # Maximum pages to OCR
    max_image_resolution_dpi: int = 300  # Maximum DPI for OCR rendering
    
    # Text extraction limits
    extract_timeout_seconds: int = 60  # Total extraction timeout
    max_text_length: int = 10_000_000  # Maximum extracted text (10MB)
    
    # Content validation
    require_valid_pdf_header: bool = True
    allow_encrypted_pdfs: bool = False
    allow_javascript: bool = False


# Default limits
DEFAULT_PDF_LIMITS = PDFSecurityLimits()


class TimeoutException(Exception):
    """Raised when operation exceeds timeout."""
    pass


@contextmanager
def timeout_handler(seconds: int):
    """
    Context manager for operation timeouts.
    
    Args:
        seconds: Timeout in seconds
        
    Raises:
        TimeoutException: If operation exceeds timeout
        
    Example:
        with timeout_handler(30):
            slow_operation()
    
    Note: Unix-only. Windows uses threading-based timeout.
    """
    def _handle_timeout(signum, frame):
        raise TimeoutException(f"Operation timed out after {seconds} seconds")
    
    # Set alarm signal
    old_handler = signal.signal(signal.SIGALRM, _handle_timeout)
    signal.alarm(seconds)
    
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)


def validate_pdf_header(file_content: bytes, limits: PDFSecurityLimits = DEFAULT_PDF_LIMITS) -> None:
    """
    Validate PDF file header (magic bytes).
    
    Args:
        file_content: Raw PDF file bytes
        limits: Security limits
        
    Raises:
        HTTPException: If not a valid PDF
        
    Example:
        validate_pdf_header(uploaded_bytes)
    """
    if not limits.require_valid_pdf_header:
        return
    
    if len(file_content) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too small to be a valid PDF"
        )
    
    # PDF files start with %PDF-
    if not file_content.startswith(b'%PDF-'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file: missing %PDF- header signature"
        )
    
    # Extract version
    header = file_content[:20].decode('latin-1', errors='ignore')
    logger.info(f"PDF header validated: {header[:10]}")


def validate_pdf_size(file_content: bytes, limits: PDFSecurityLimits = DEFAULT_PDF_LIMITS) -> None:
    """
    Validate PDF file size.
    
    Args:
        file_content: Raw PDF file bytes
        limits: Security limits
        
    Raises:
        HTTPException: If file exceeds size limit
        
    Example:
        validate_pdf_size(uploaded_bytes)
    """
    file_size = len(file_content)
    
    if file_size > limits.max_pdf_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"PDF file size ({file_size / (1024 * 1024):.1f} MB) exceeds "
                f"maximum allowed ({limits.max_pdf_size_mb} MB)"
            )
        )
    
    logger.info(f"PDF size validated: {file_size / (1024 * 1024):.2f} MB")


def validate_pdf_structure(file_content: bytes, limits: PDFSecurityLimits = DEFAULT_PDF_LIMITS) -> dict:
    """
    Validate PDF structure and extract metadata.
    
    Args:
        file_content: Raw PDF file bytes
        limits: Security limits
        
    Returns:
        Dictionary with PDF metadata
        
    Raises:
        HTTPException: If PDF structure is invalid or exceeds limits
        
    Example:
        metadata = validate_pdf_structure(uploaded_bytes)
        print(f"Pages: {metadata['page_count']}")
    """
    try:
        import fitz  # PyMuPDF
        
        doc = fitz.open(stream=file_content, filetype="pdf")
        
        try:
            page_count = doc.page_count
            
            # Check page count
            if page_count > limits.max_pages:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=(
                        f"PDF contains {page_count} pages, exceeding maximum of {limits.max_pages}. "
                        f"Please split into multiple files."
                    )
                )
            
            # Check for encryption
            if doc.is_encrypted and not limits.allow_encrypted_pdfs:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Encrypted PDFs are not allowed for security reasons"
                )
            
            # Check for JavaScript
            if not limits.allow_javascript:
                # Check for JavaScript actions
                has_js = False
                for page in doc:
                    if page.get_text("dict").get("scripts"):
                        has_js = True
                        break
                
                if has_js:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="PDFs with JavaScript are not allowed for security reasons"
                    )
            
            # Extract metadata
            metadata = {
                "page_count": page_count,
                "is_encrypted": doc.is_encrypted,
                "format": doc.metadata.get("format", "Unknown"),
                "title": doc.metadata.get("title", ""),
                "author": doc.metadata.get("author", ""),
                "producer": doc.metadata.get("producer", ""),
            }
            
            logger.info(f"PDF structure validated: {page_count} pages, encrypted={doc.is_encrypted}")
            
            return metadata
        
        finally:
            doc.close()
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse PDF structure: {str(e)}"
        )


def safe_extract_text(
    file_content: bytes,
    limits: PDFSecurityLimits = DEFAULT_PDF_LIMITS,
    extraction_func: Optional[Callable[[bytes], Any]] = None
) -> Any:
    """
    Safely extract text from PDF with timeout protection.
    
    Args:
        file_content: Raw PDF file bytes
        limits: Security limits
        extraction_func: Custom extraction function (or None for default)
        
    Returns:
        Extraction result
        
    Raises:
        HTTPException: If extraction fails or times out
        
    Example:
        result = safe_extract_text(uploaded_bytes)
        print(result.text)
    """
    # Validate before extraction
    validate_pdf_header(file_content, limits)
    validate_pdf_size(file_content, limits)
    metadata = validate_pdf_structure(file_content, limits)
    
    # Default extraction function
    if extraction_func is None:
        from app.services.pdf_extractor import extract_text_with_fallback
        extraction_func = extract_text_with_fallback
    
    # Extract with timeout
    try:
        # Note: timeout_handler requires Unix. For Windows, use threading-based timeout
        try:
            with timeout_handler(limits.extract_timeout_seconds):
                result = extraction_func(file_content)
        except (NameError, AttributeError):
            # Windows fallback - no signal support
            logger.warning("Signal-based timeout not available (Windows). Using no timeout.")
            result = extraction_func(file_content)
        
        # Validate extracted text length
        if hasattr(result, 'text'):
            text_length = len(result.text or "")
            if text_length > limits.max_text_length:
                logger.warning(f"Extracted text truncated from {text_length} to {limits.max_text_length} characters")
                result.text = result.text[:limits.max_text_length]
        
        return result
    
    except TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail=f"PDF extraction timed out after {limits.extract_timeout_seconds} seconds. File may be malformed or too complex."
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"PDF extraction failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to extract text from PDF: {str(e)}"
        )


def safe_ocr_page(
    page_data: bytes,
    page_number: int,
    limits: PDFSecurityLimits = DEFAULT_PDF_LIMITS
) -> Optional[str]:
    """
    Safely perform OCR on a single PDF page with timeout.
    
    Args:
        page_data: Page image data
        page_number: Page number (for logging)
        limits: Security limits
        
    Returns:
        Extracted text or None if OCR fails
        
    Example:
        text = safe_ocr_page(page_image, page_num=5)
    """
    try:
        import pytesseract
        from PIL import Image
        
        # Limit image resolution
        img = Image.open(io.BytesIO(page_data))
        
        # Check image size
        width, height = img.size
        max_dimension = limits.max_image_resolution_dpi * 11  # 11 inches max (letter size)
        
        if width > max_dimension or height > max_dimension:
            # Resize to prevent memory exhaustion
            scale = max_dimension / max(width, height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            logger.info(f"Page {page_number} resized from {width}x{height} to {new_width}x{new_height}")
        
        # OCR with timeout
        try:
            with timeout_handler(limits.ocr_timeout_seconds):
                text = pytesseract.image_to_string(img, lang="eng", timeout=limits.ocr_timeout_seconds)
        except (NameError, AttributeError):
            # Windows fallback
            text = pytesseract.image_to_string(img, lang="eng")
        
        return text.strip() if text else None
    
    except TimeoutException:
        logger.warning(f"OCR timeout on page {page_number} after {limits.ocr_timeout_seconds}s")
        return None
    except Exception as e:
        logger.warning(f"OCR failed on page {page_number}: {str(e)}")
        return None


def check_pdf_exploits(file_content: bytes) -> None:
    """
    Check for known PDF exploit patterns.
    
    SECURITY: Detects common malicious patterns in PDF files.
    
    Args:
        file_content: Raw PDF file bytes
        
    Raises:
        HTTPException: If exploit patterns detected
        
    Example:
        check_pdf_exploits(uploaded_bytes)
    """
    # Check for null bytes in first 1KB (indicator of malformed PDF)
    if b'\x00' * 100 in file_content[:1024]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PDF contains suspicious null byte sequences"
        )
    
    # Check for excessive nesting (potential DoS)
    nesting_count = file_content.count(b'<<')
    if nesting_count > 10000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PDF contains excessive object nesting ({nesting_count}), may be malicious"
        )
    
    # Check for shell commands (rarely legitimate)
    dangerous_patterns = [
        b'/Launch',
        b'/JavaScript',
        b'/JS',
        b'/GoToE',
        b'/GoToR',
        b'/URI',
    ]
    
    for pattern in dangerous_patterns:
        if pattern in file_content:
            logger.warning(f"PDF contains potentially dangerous pattern: {pattern}")
            # Note: Not blocking by default, but logging for audit


# Public API
__all__ = [
    'PDFSecurityLimits',
    'DEFAULT_PDF_LIMITS',
    'TimeoutException',
    'validate_pdf_header',
    'validate_pdf_size',
    'validate_pdf_structure',
    'safe_extract_text',
    'safe_ocr_page',
    'check_pdf_exploits',
    'timeout_handler',
]
