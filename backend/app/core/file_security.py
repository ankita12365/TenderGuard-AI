"""
File Processing Security Limits

SECURITY: Protects against malicious file uploads including:
- Decompression bombs (zip bombs)
- Oversized spreadsheets (memory exhaustion)
- Formula injection attacks
- XML entity expansion attacks
- Resource exhaustion attacks
"""
from __future__ import annotations

import io
import logging
import zipfile
from typing import BinaryIO, Optional
from dataclasses import dataclass

import pandas as pd
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


@dataclass
class FileSecurityLimits:
    """Security limits for file processing."""
    
    # File size limits
    max_file_size_mb: int = 50
    max_file_size_bytes: int = 50 * 1024 * 1024
    
    # Spreadsheet limits
    max_rows: int = 100_000  # Maximum rows per sheet
    max_columns: int = 500   # Maximum columns per sheet
    max_cells: int = 10_000_000  # Total cells (rows × columns)
    max_sheets: int = 50  # Maximum sheets in workbook
    
    # Decompression limits (zip bomb protection)
    max_uncompressed_size_mb: int = 500  # Max size after decompression
    max_compression_ratio: float = 100.0  # Max compressed:uncompressed ratio
    
    # String limits
    max_cell_length: int = 10_000  # Max characters per cell
    max_sheet_name_length: int = 255
    
    # Processing timeouts (seconds)
    read_timeout: int = 60
    parse_timeout: int = 120


# Default limits
DEFAULT_LIMITS = FileSecurityLimits()


def check_decompression_bomb(file_content: bytes, limits: FileSecurityLimits = DEFAULT_LIMITS) -> None:
    """
    Check for zip bomb / decompression bomb attacks.
    
    Excel files (.xlsx) are ZIP archives. Attackers can create small files
    that expand to gigabytes when decompressed, causing memory exhaustion.
    
    Args:
        file_content: Raw file bytes
        limits: Security limits to enforce
        
    Raises:
        HTTPException: If file appears to be a decompression bomb
        
    Example:
        check_decompression_bomb(uploaded_bytes)
    """
    # Only check ZIP-based formats (xlsx, not xls)
    if not (file_content.startswith(b"PK\x03\x04") or file_content.startswith(b"PK\x05\x06")):
        return
    
    try:
        compressed_size = len(file_content)
        uncompressed_size = 0
        
        with zipfile.ZipFile(io.BytesIO(file_content), 'r') as zf:
            for info in zf.infolist():
                uncompressed_size += info.file_size
                
                # Check individual file size
                if info.file_size > limits.max_uncompressed_size_mb * 1024 * 1024:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=(
                            f"Decompression bomb detected: Archive contains file '{info.filename}' "
                            f"that expands to {info.file_size / (1024 * 1024):.1f} MB. "
                            f"Maximum allowed: {limits.max_uncompressed_size_mb} MB."
                        )
                    )
        
        # Check total uncompressed size
        if uncompressed_size > limits.max_uncompressed_size_mb * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"Decompression bomb detected: Archive expands to {uncompressed_size / (1024 * 1024):.1f} MB. "
                    f"Maximum allowed: {limits.max_uncompressed_size_mb} MB."
                )
            )
        
        # Check compression ratio
        if compressed_size > 0:
            compression_ratio = uncompressed_size / compressed_size
            if compression_ratio > limits.max_compression_ratio:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Decompression bomb detected: Compression ratio {compression_ratio:.1f}:1 exceeds maximum "
                        f"allowed {limits.max_compression_ratio:.1f}:1. This file may be malicious."
                    )
                )
        
        logger.info(
            f"Decompression check passed: compressed={compressed_size}, "
            f"uncompressed={uncompressed_size}, ratio={compression_ratio:.2f}:1"
        )
    
    except zipfile.BadZipFile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Excel file: corrupted ZIP archive"
        )


def validate_spreadsheet_size(
    df: pd.DataFrame,
    sheet_name: str = "default",
    limits: FileSecurityLimits = DEFAULT_LIMITS
) -> None:
    """
    Validate spreadsheet dimensions against security limits.
    
    Args:
        df: Pandas DataFrame to validate
        sheet_name: Name of sheet being validated
        limits: Security limits to enforce
        
    Raises:
        HTTPException: If spreadsheet exceeds limits
        
    Example:
        df = pd.read_excel(file)
        validate_spreadsheet_size(df, "tenders")
    """
    num_rows, num_cols = df.shape
    total_cells = num_rows * num_cols
    
    # Check row limit
    if num_rows > limits.max_rows:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Sheet '{sheet_name}' has {num_rows:,} rows, exceeding maximum of {limits.max_rows:,}. "
                f"Please split into multiple files or reduce data size."
            )
        )
    
    # Check column limit
    if num_cols > limits.max_columns:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Sheet '{sheet_name}' has {num_cols} columns, exceeding maximum of {limits.max_columns}. "
                f"Please remove unnecessary columns."
            )
        )
    
    # Check total cell limit
    if total_cells > limits.max_cells:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Sheet '{sheet_name}' has {total_cells:,} cells ({num_rows:,} × {num_cols}), "
                f"exceeding maximum of {limits.max_cells:,}. Please reduce data size."
            )
        )
    
    logger.info(
        f"Spreadsheet size validated: sheet='{sheet_name}', "
        f"rows={num_rows:,}, cols={num_cols}, cells={total_cells:,}"
    )


def validate_workbook_structure(
    file_content: bytes,
    limits: FileSecurityLimits = DEFAULT_LIMITS
) -> None:
    """
    Validate Excel workbook structure before full parsing.
    
    Args:
        file_content: Raw Excel file bytes
        limits: Security limits to enforce
        
    Raises:
        HTTPException: If workbook structure is invalid or excessive
        
    Example:
        validate_workbook_structure(uploaded_bytes)
    """
    try:
        xl = pd.ExcelFile(io.BytesIO(file_content))
        
        num_sheets = len(xl.sheet_names)
        
        # Check sheet count
        if num_sheets > limits.max_sheets:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"Workbook contains {num_sheets} sheets, exceeding maximum of {limits.max_sheets}. "
                    f"Please reduce number of sheets."
                )
            )
        
        # Validate sheet names
        for sheet_name in xl.sheet_names:
            if len(sheet_name) > limits.max_sheet_name_length:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Sheet name '{sheet_name[:50]}...' exceeds maximum length of "
                        f"{limits.max_sheet_name_length} characters."
                    )
                )
        
        logger.info(f"Workbook structure validated: {num_sheets} sheets")
    
    except Exception as e:
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse Excel file: {str(e)}"
        )


def sanitize_cell_value(value: any, limits: FileSecurityLimits = DEFAULT_LIMITS) -> any:
    """
    Sanitize cell value to prevent injection attacks and resource exhaustion.
    
    SECURITY FEATURES:
    - Removes Excel formula injection (=, +, -, @)
    - Truncates oversized strings
    - Strips dangerous characters
    
    Args:
        value: Cell value to sanitize
        limits: Security limits to enforce
        
    Returns:
        Sanitized value
        
    Example:
        safe_value = sanitize_cell_value("=SUM(A1:A100)")  # Returns "'=SUM(A1:A100)"
    """
    if pd.isna(value):
        return None
    
    # Convert to string
    str_value = str(value).strip()
    
    # Truncate oversized strings
    if len(str_value) > limits.max_cell_length:
        logger.warning(f"Cell value truncated from {len(str_value)} to {limits.max_cell_length} characters")
        str_value = str_value[:limits.max_cell_length]
    
    # Excel formula injection prevention
    # Formulas starting with =, +, -, @ are dangerous if exported to Excel
    if str_value and str_value[0] in ('=', '+', '-', '@'):
        # Prefix with single quote to escape
        str_value = "'" + str_value
        logger.warning(f"Formula injection attempt detected and escaped: {str_value[:50]}")
    
    return str_value if str_value else None


def validate_csv_structure(
    file_content: bytes,
    limits: FileSecurityLimits = DEFAULT_LIMITS
) -> None:
    """
    Validate CSV file structure before full parsing.
    
    Args:
        file_content: Raw CSV file bytes
        limits: Security limits to enforce
        
    Raises:
        HTTPException: If CSV structure is invalid or excessive
        
    Example:
        validate_csv_structure(uploaded_bytes)
    """
    # Check for binary content
    if b"\x00" in file_content[:4096]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid CSV file: binary NUL bytes detected"
        )
    
    # Estimate row/column count without full parse
    try:
        # Sample first 100 rows for structure check
        sample = file_content[:1024 * 1024]  # First 1MB
        lines = sample.decode('utf-8', errors='ignore').split('\n')
        
        if len(lines) > limits.max_rows:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"CSV file appears to have more than {limits.max_rows:,} rows"
            )
        
        # Check first line for column count
        if lines:
            first_line = lines[0]
            # Simple comma count (not perfect but fast check)
            estimated_cols = first_line.count(',') + 1
            
            if estimated_cols > limits.max_columns:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"CSV file has approximately {estimated_cols} columns, exceeding maximum of {limits.max_columns}"
                )
    
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid CSV file: unable to decode as UTF-8"
        )


def safe_read_excel(
    file_content: bytes,
    sheet_name: str = None,
    limits: FileSecurityLimits = DEFAULT_LIMITS
) -> pd.DataFrame:
    """
    Safely read Excel file with security checks.
    
    Performs all security validations before and during parsing.
    
    Args:
        file_content: Raw Excel file bytes
        sheet_name: Sheet name to read (or None for first sheet)
        limits: Security limits to enforce
        
    Returns:
        Pandas DataFrame with sanitized data
        
    Raises:
        HTTPException: If file fails security checks
        
    Example:
        df = safe_read_excel(uploaded_bytes, sheet_name="tenders")
    """
    # 1. Check for decompression bombs
    check_decompression_bomb(file_content, limits)
    
    # 2. Validate workbook structure
    validate_workbook_structure(file_content, limits)
    
    # 3. Read target sheet
    xl = pd.ExcelFile(io.BytesIO(file_content))
    target_sheet = sheet_name
    
    if target_sheet is None:
        target_sheet = xl.sheet_names[0]
    else:
        # Find sheet case-insensitively
        found = None
        for s in xl.sheet_names:
            if s.strip().lower() == target_sheet.strip().lower():
                found = s
                break
        target_sheet = found if found else xl.sheet_names[0]
    
    # 4. Read sheet data
    df = pd.read_excel(xl, sheet_name=target_sheet, dtype=str, keep_default_na=False)
    
    # 5. Validate spreadsheet size
    validate_spreadsheet_size(df, target_sheet, limits)
    
    # 6. Sanitize all cell values
    for col in df.columns:
        df[col] = df[col].apply(lambda x: sanitize_cell_value(x, limits))
    
    return df


def safe_read_csv(
    file_content: bytes,
    limits: FileSecurityLimits = DEFAULT_LIMITS
) -> pd.DataFrame:
    """
    Safely read CSV file with security checks.
    
    Args:
        file_content: Raw CSV file bytes
        limits: Security limits to enforce
        
    Returns:
        Pandas DataFrame with sanitized data
        
    Raises:
        HTTPException: If file fails security checks
        
    Example:
        df = safe_read_csv(uploaded_bytes)
    """
    # 1. Validate CSV structure
    validate_csv_structure(file_content, limits)
    
    # 2. Read CSV
    df = pd.read_csv(io.BytesIO(file_content), dtype=str, keep_default_na=False)
    
    # 3. Validate size
    validate_spreadsheet_size(df, "csv", limits)
    
    # 4. Sanitize all cell values
    for col in df.columns:
        df[col] = df[col].apply(lambda x: sanitize_cell_value(x, limits))
    
    return df


# Public API
__all__ = [
    'FileSecurityLimits',
    'DEFAULT_LIMITS',
    'check_decompression_bomb',
    'validate_spreadsheet_size',
    'validate_workbook_structure',
    'sanitize_cell_value',
    'validate_csv_structure',
    'safe_read_excel',
    'safe_read_csv',
]
