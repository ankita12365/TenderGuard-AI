"""
Ingestion validation logic.

validate_tender_row() and validate_bid_row() each return a
ValidationResult that carries either a clean Pydantic model or a
QuarantineReason + human-readable detail string.

The calling ingestion service decides whether to write the clean object
to the DB or write the rejected row to the quarantine table.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from app.models.quarantine import QuarantineReason
from app.schemas.tender import TenderCreate
from app.schemas.bid import BidCreate
from app.schemas.vendor import VendorCreate

# Simple RFC-5322-ish email pattern (not exhaustive; EmailStr used in schema)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------

@dataclass
class ValidationResult:
    """Holds either a validated object or a quarantine reason."""
    ok:            bool
    data:          Optional[Any]           = None   # TenderCreate / BidCreate / VendorCreate
    reason:        Optional[QuarantineReason] = None
    reason_detail: Optional[str]           = None

    @classmethod
    def success(cls, data: Any) -> "ValidationResult":
        return cls(ok=True, data=data)

    @classmethod
    def failure(cls, reason: QuarantineReason, detail: str) -> "ValidationResult":
        return cls(ok=False, reason=reason, reason_detail=detail)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _str(row: dict, key: str) -> str:
    """Return stripped string or empty string for a row field."""
    v = row.get(key)
    if v is None:
        return ""
    return str(v).strip()


_CURRENCY_STRIP_RE = re.compile(r"(?i)\b(?:USD|SGD|KES|EUR|GBP|INR)\b|[$€£,]")


def _float_or_none(row: dict, key: str) -> Optional[float]:
    v = row.get(key)
    if v is None or str(v).strip() == "":
        return None
    try:
        if isinstance(v, (int, float)):
            return float(v)
        cleaned = _CURRENCY_STRIP_RE.sub("", str(v)).strip()
        return float(cleaned)
    except (TypeError, ValueError):
        return None


def _date_or_none(row: dict, key: str) -> Optional[datetime]:
    v = row.get(key)
    if v is None or str(v).strip() == "":
        return None
    if isinstance(v, datetime):
        return v
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d",
                "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(str(v).strip(), fmt)
        except ValueError:
            continue
    return None


def _bool_or_false(row: dict, key: str) -> bool:
    v = row.get(key)
    if v is None:
        return False
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("1", "true", "yes", "y")


# ---------------------------------------------------------------------------
# Public validators
# ---------------------------------------------------------------------------

def validate_tender_row(
    row: dict[str, Any],
    seen_titles: Optional[set[str]] = None,
) -> ValidationResult:
    """
    Validate a single tender dict (from CSV/Excel).

    Rules enforced:
      - title must be non-empty
      - estimated_value, if present, must be ≥ 0
      - deadline, if present, must parse to a valid date
      - deadline must not precede published_date when both are present
      - title deduplication within the current batch (seen_titles set)
    """
    title = _str(row, "title")
    if not title:
        return ValidationResult.failure(
            QuarantineReason.MISSING_TITLE,
            "Row is missing a non-empty 'title' field.",
        )

    estimated_value = _float_or_none(row, "estimated_value")
    if estimated_value is not None and estimated_value < 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"estimated_value={estimated_value} is negative.",
        )

    published_date = _date_or_none(row, "published_date")
    deadline       = _date_or_none(row, "deadline")

    raw_deadline = _str(row, "deadline")
    if raw_deadline and deadline is None:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"Could not parse deadline value: {raw_deadline!r}",
        )

    if published_date and deadline and deadline < published_date:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"deadline ({deadline.date()}) is before published_date ({published_date.date()}).",
        )

    if seen_titles is not None:
        key = title.lower()
        if key in seen_titles:
            return ValidationResult.failure(
                QuarantineReason.DUPLICATE_TENDER_REF,
                f"Duplicate tender title in this batch: {title!r}",
            )
        seen_titles.add(key)

    try:
        ref_id = _str(row, "tender_id") or _str(row, "reference_number") or _str(row, "tender_no")
        doc_url = _str(row, "source_document_url")
        if not doc_url and ref_id:
            doc_url = f"ref://{ref_id}"

        obj = TenderCreate(
            title               = title,
            department          = _str(row, "department") or None,
            estimated_value     = estimated_value,
            currency            = _str(row, "currency") or "USD",
            published_date      = published_date,
            deadline            = deadline,
            category            = _str(row, "category") or None,
            description         = _str(row, "description") or None,
            source_document_url = doc_url,
            status              = _str(row, "status") or "open",
        )
    except Exception as exc:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Pydantic validation failed: {exc}",
        )

    return ValidationResult.success(obj)


def validate_relationship_row(
    row: dict[str, Any],
    seen_pairs: Optional[set[tuple[int, int, str]]] = None,
) -> ValidationResult:
    """Validate a single vendor_relationship dict."""
    from app.models.vendor_relationship import RelationshipType

    try:
        va = int(row.get("vendor_a_id", 0))
        vb = int(row.get("vendor_b_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "vendor_a_id and vendor_b_id must resolve to positive integers.",
        )

    if va <= 0 or vb <= 0 or va == vb:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid vendor pair ({va}, {vb}): both IDs must be positive and distinct.",
        )

    raw_type = _str(row, "relationship_type").lower()
    try:
        rtype = RelationshipType(raw_type)
    except ValueError:
        valid = [e.value for e in RelationshipType]
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid relationship_type {raw_type!r}; expected one of {valid}.",
        )

    conf = _float_or_none(row, "confidence_score")
    if conf is None:
        conf = 1.0
    if conf < 0.0 or conf > 1.0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"confidence_score={conf} must be between 0.0 and 1.0.",
        )

    first_obs = _date_or_none(row, "first_observed")
    last_obs = _date_or_none(row, "last_observed")
    if _str(row, "first_observed") and first_obs is None:
        return ValidationResult.failure(QuarantineReason.INVALID_DATE, "Invalid first_observed date.")
    if _str(row, "last_observed") and last_obs is None:
        return ValidationResult.failure(QuarantineReason.INVALID_DATE, "Invalid last_observed date.")

    lo, hi = min(va, vb), max(va, vb)
    if seen_pairs is not None:
        key = (lo, hi, rtype.value)
        if key in seen_pairs:
            return ValidationResult.failure(
                QuarantineReason.DUPLICATE_BID_ID,
                f"Duplicate relationship ({lo}, {hi}, {rtype.value}) in batch.",
            )
        seen_pairs.add(key)

    return ValidationResult.success({
        "vendor_a_id": lo,
        "vendor_b_id": hi,
        "relationship_type": rtype,
        "confidence_score": round(conf, 4),
        "first_observed": first_obs.date() if first_obs else None,
        "last_observed": last_obs.date() if last_obs else None,
    })


def validate_historical_award_row(row: dict[str, Any]) -> ValidationResult:
    """Validate a historical procurement award row (GeBIZ-compatible)."""
    title = _str(row, "title") or _str(row, "tender_description")
    if not title:
        return ValidationResult.failure(
            QuarantineReason.MISSING_TITLE,
            "Historical award row is missing 'title' (or 'tender_description').",
        )

    supplier = _str(row, "supplier_name") or _str(row, "vendor_name")
    if not supplier or supplier.lower() in ("awarded to no suppliers", "unknown", "n/a"):
        return ValidationResult.failure(
            QuarantineReason.MISSING_VENDOR_NAME,
            f"Historical award row has missing or invalid supplier_name: {supplier!r}.",
        )

    amt = _float_or_none(row, "awarded_amt")
    if amt is None:
        amt = _float_or_none(row, "bid_amount")
    if amt is None or amt <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"awarded_amt must be > 0 (got {row.get('awarded_amt') or row.get('bid_amount')!r}).",
        )

    raw_dt = _str(row, "award_date") or _str(row, "published_date")
    award_dt = _date_or_none(row, "award_date") or _date_or_none(row, "published_date")
    if raw_dt and award_dt is None:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"Could not parse award_date: {raw_dt!r}",
        )

    return ValidationResult.success({
        "tender_no": _str(row, "tender_no") or _str(row, "tender_id") or None,
        "title": title,
        "department": _str(row, "department") or _str(row, "agency") or "Unspecified",
        "category": _str(row, "category") or None,
        "supplier_name": supplier,
        "registration_number": _str(row, "registration_number") or None,
        "awarded_amt": amt,
        "currency": _str(row, "currency") or "USD",
        "award_date": award_dt,
    })


def validate_boq_row(row: dict[str, Any]) -> ValidationResult:
    """Validate a single BOQ item row (`tender_id` & `vendor_id` already resolved to ints)."""
    try:
        tender_id = int(row.get("tender_id", 0))
        vendor_id = int(row.get("vendor_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row tender_id and vendor_id must resolve to positive integers.",
        )
    if tender_id <= 0 or vendor_id <= 0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row tender_id and vendor_id must be positive integers.",
        )

    item_code = _str(row, "item_code")
    item_desc = _str(row, "item_description") or _str(row, "description")
    if not item_code or not item_desc:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row requires non-empty item_code and item_description.",
        )

    qty = _float_or_none(row, "quantity")
    if qty is None or qty <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ quantity must be > 0 (got {row.get('quantity')!r}).",
        )

    unit_price = _float_or_none(row, "unit_price")
    if unit_price is None or unit_price <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ unit_price must be > 0 (got {row.get('unit_price')!r}).",
        )

    benchmark_price = _float_or_none(row, "benchmark_price")
    if benchmark_price is not None and benchmark_price < 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ benchmark_price cannot be negative (got {benchmark_price}).",
        )

    total_amount = _float_or_none(row, "total_amount")
    if total_amount is None:
        total_amount = round(qty * unit_price, 2)

    return ValidationResult.success({
        "tender_id": tender_id,
        "vendor_id": vendor_id,
        "item_code": item_code,
        "item_description": item_desc,
        "quantity": qty,
        "unit": _str(row, "unit") or None,
        "unit_price": unit_price,
        "benchmark_price": benchmark_price,
        "total_amount": total_amount,
        "currency": _str(row, "currency") or "INR",
    })


def validate_bid_row(
    row: dict[str, Any],
    seen_bid_keys: Optional[set[tuple]] = None,
) -> ValidationResult:
    """
    Validate a single bid dict.

    Rules enforced:
      - tender_id must be a positive integer
      - vendor_id must be a positive integer
      - bid_amount must be > 0
      - (tender_id, vendor_id) pair must be unique within the batch
      - submission_date, if present, must parse correctly
    """
    try:
        tender_id = int(row.get("tender_id", 0))
        vendor_id = int(row.get("vendor_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "tender_id and vendor_id must be integers.",
        )

    if tender_id <= 0 or vendor_id <= 0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid foreign keys: tender_id={tender_id}, vendor_id={vendor_id}.",
        )

    bid_amount = _float_or_none(row, "bid_amount")
    if bid_amount is None:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "bid_amount is missing or non-numeric.",
        )
    if bid_amount <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"bid_amount={bid_amount} must be greater than zero.",
        )

    submission_date = _date_or_none(row, "submission_date")
    raw_sub_date    = _str(row, "submission_date")
    if raw_sub_date and submission_date is None:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"Could not parse submission_date: {raw_sub_date!r}",
        )

    if seen_bid_keys is not None:
        key = (tender_id, vendor_id)
        if key in seen_bid_keys:
            return ValidationResult.failure(
                QuarantineReason.DUPLICATE_BID_ID,
                f"Duplicate (tender_id={tender_id}, vendor_id={vendor_id}) in this batch.",
            )
        seen_bid_keys.add(key)

    try:
        obj = BidCreate(
            tender_id       = tender_id,
            vendor_id       = vendor_id,
            bid_amount      = bid_amount,
            submission_date = submission_date,
            is_winner       = _bool_or_false(row, "is_winner"),
            technical_score = _float_or_none(row, "technical_score"),
            financial_score = _float_or_none(row, "financial_score"),
        )
    except Exception as exc:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Pydantic validation failed: {exc}",
        )

    return ValidationResult.success(obj)


def validate_relationship_row(
    row: dict[str, Any],
    seen_pairs: Optional[set[tuple[int, int, str]]] = None,
) -> ValidationResult:
    """Validate a single vendor_relationship dict."""
    from app.models.vendor_relationship import RelationshipType

    try:
        va = int(row.get("vendor_a_id", 0))
        vb = int(row.get("vendor_b_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "vendor_a_id and vendor_b_id must resolve to positive integers.",
        )

    if va <= 0 or vb <= 0 or va == vb:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid vendor pair ({va}, {vb}): both IDs must be positive and distinct.",
        )

    raw_type = _str(row, "relationship_type").lower()
    try:
        rtype = RelationshipType(raw_type)
    except ValueError:
        valid = [e.value for e in RelationshipType]
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid relationship_type {raw_type!r}; expected one of {valid}.",
        )

    conf = _float_or_none(row, "confidence_score")
    if conf is None:
        conf = 1.0
    if conf < 0.0 or conf > 1.0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"confidence_score={conf} must be between 0.0 and 1.0.",
        )

    first_obs = _date_or_none(row, "first_observed")
    last_obs = _date_or_none(row, "last_observed")
    if _str(row, "first_observed") and first_obs is None:
        return ValidationResult.failure(QuarantineReason.INVALID_DATE, "Invalid first_observed date.")
    if _str(row, "last_observed") and last_obs is None:
        return ValidationResult.failure(QuarantineReason.INVALID_DATE, "Invalid last_observed date.")

    lo, hi = min(va, vb), max(va, vb)
    if seen_pairs is not None:
        key = (lo, hi, rtype.value)
        if key in seen_pairs:
            return ValidationResult.failure(
                QuarantineReason.DUPLICATE_BID_ID,
                f"Duplicate relationship ({lo}, {hi}, {rtype.value}) in batch.",
            )
        seen_pairs.add(key)

    return ValidationResult.success({
        "vendor_a_id": lo,
        "vendor_b_id": hi,
        "relationship_type": rtype,
        "confidence_score": round(conf, 4),
        "first_observed": first_obs.date() if first_obs else None,
        "last_observed": last_obs.date() if last_obs else None,
    })


def validate_historical_award_row(row: dict[str, Any]) -> ValidationResult:
    """Validate a historical procurement award row (GeBIZ-compatible)."""
    title = _str(row, "title") or _str(row, "tender_description")
    if not title:
        return ValidationResult.failure(
            QuarantineReason.MISSING_TITLE,
            "Historical award row is missing 'title' (or 'tender_description').",
        )

    supplier = _str(row, "supplier_name") or _str(row, "vendor_name")
    if not supplier or supplier.lower() in ("awarded to no suppliers", "unknown", "n/a"):
        return ValidationResult.failure(
            QuarantineReason.MISSING_VENDOR_NAME,
            f"Historical award row has missing or invalid supplier_name: {supplier!r}.",
        )

    amt = _float_or_none(row, "awarded_amt")
    if amt is None:
        amt = _float_or_none(row, "bid_amount")
    if amt is None or amt <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"awarded_amt must be > 0 (got {row.get('awarded_amt') or row.get('bid_amount')!r}).",
        )

    raw_dt = _str(row, "award_date") or _str(row, "published_date")
    award_dt = _date_or_none(row, "award_date") or _date_or_none(row, "published_date")
    if raw_dt and award_dt is None:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"Could not parse award_date: {raw_dt!r}",
        )

    return ValidationResult.success({
        "tender_no": _str(row, "tender_no") or _str(row, "tender_id") or None,
        "title": title,
        "department": _str(row, "department") or _str(row, "agency") or "Unspecified",
        "category": _str(row, "category") or None,
        "supplier_name": supplier,
        "registration_number": _str(row, "registration_number") or None,
        "awarded_amt": amt,
        "currency": _str(row, "currency") or "USD",
        "award_date": award_dt,
    })


def validate_boq_row(row: dict[str, Any]) -> ValidationResult:
    """Validate a single BOQ item row (`tender_id` & `vendor_id` already resolved to ints)."""
    try:
        tender_id = int(row.get("tender_id", 0))
        vendor_id = int(row.get("vendor_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row tender_id and vendor_id must resolve to positive integers.",
        )
    if tender_id <= 0 or vendor_id <= 0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row tender_id and vendor_id must be positive integers.",
        )

    item_code = _str(row, "item_code")
    item_desc = _str(row, "item_description") or _str(row, "description")
    if not item_code or not item_desc:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row requires non-empty item_code and item_description.",
        )

    qty = _float_or_none(row, "quantity")
    if qty is None or qty <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ quantity must be > 0 (got {row.get('quantity')!r}).",
        )

    unit_price = _float_or_none(row, "unit_price")
    if unit_price is None or unit_price <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ unit_price must be > 0 (got {row.get('unit_price')!r}).",
        )

    benchmark_price = _float_or_none(row, "benchmark_price")
    if benchmark_price is not None and benchmark_price < 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ benchmark_price cannot be negative (got {benchmark_price}).",
        )

    total_amount = _float_or_none(row, "total_amount")
    if total_amount is None:
        total_amount = round(qty * unit_price, 2)

    return ValidationResult.success({
        "tender_id": tender_id,
        "vendor_id": vendor_id,
        "item_code": item_code,
        "item_description": item_desc,
        "quantity": qty,
        "unit": _str(row, "unit") or None,
        "unit_price": unit_price,
        "benchmark_price": benchmark_price,
        "total_amount": total_amount,
        "currency": _str(row, "currency") or "INR",
    })


def validate_vendor_row(
    row: dict[str, Any],
    seen_reg_numbers: Optional[set[str]] = None,
) -> ValidationResult:
    """
    Validate a single vendor dict.

    Rules enforced:
      - name must be non-empty
      - registration_number must be non-empty
      - contact_email, if present, must look like an email address
      - registration_number must be unique within the batch
    """
    name = _str(row, "name")
    if not name:
        return ValidationResult.failure(
            QuarantineReason.MISSING_VENDOR_NAME,
            "Row is missing a non-empty 'name' field.",
        )

    reg_number = _str(row, "registration_number")
    if not reg_number:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "Row is missing a 'registration_number'.",
        )

    email = _str(row, "contact_email") or None
    if email and not _EMAIL_RE.match(email):
        return ValidationResult.failure(
            QuarantineReason.INVALID_EMAIL,
            f"contact_email={email!r} does not look like a valid address.",
        )

    if seen_reg_numbers is not None:
        key = reg_number.upper()
        if key in seen_reg_numbers:
            return ValidationResult.failure(
                QuarantineReason.DUPLICATE_TENDER_REF,   # closest reason; schema_error also acceptable
                f"Duplicate registration_number in this batch: {reg_number!r}",
            )
        seen_reg_numbers.add(key)

    # Parse directors: accept comma-separated string or JSON array
    directors_raw = row.get("directors", "")
    if isinstance(directors_raw, list):
        directors = directors_raw
    elif isinstance(directors_raw, str) and directors_raw.strip():
        stripped = directors_raw.strip()
        if stripped.startswith("["):
            try:
                directors = json.loads(stripped)
            except json.JSONDecodeError:
                directors = [d.strip() for d in stripped.split(",") if d.strip()]
        else:
            directors = [d.strip() for d in stripped.split(",") if d.strip()]
    else:
        directors = []

    inc_date = _date_or_none(row, "incorporation_date")
    raw_inc  = _str(row, "incorporation_date")
    if raw_inc and inc_date is None:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"Could not parse incorporation_date: {raw_inc!r}",
        )

    try:
        obj = VendorCreate(
            name                = name,
            registration_number = reg_number,
            address             = _str(row, "address") or None,
            incorporation_date  = inc_date.date() if inc_date else None,
            directors           = directors,
            contact_email       = email,
        )
    except Exception as exc:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Pydantic validation failed: {exc}",
        )

    return ValidationResult.success(obj)


def validate_relationship_row(
    row: dict[str, Any],
    seen_pairs: Optional[set[tuple[int, int, str]]] = None,
) -> ValidationResult:
    """Validate a single vendor_relationship dict."""
    from app.models.vendor_relationship import RelationshipType

    try:
        va = int(row.get("vendor_a_id", 0))
        vb = int(row.get("vendor_b_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "vendor_a_id and vendor_b_id must resolve to positive integers.",
        )

    if va <= 0 or vb <= 0 or va == vb:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid vendor pair ({va}, {vb}): both IDs must be positive and distinct.",
        )

    raw_type = _str(row, "relationship_type").lower()
    try:
        rtype = RelationshipType(raw_type)
    except ValueError:
        valid = [e.value for e in RelationshipType]
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"Invalid relationship_type {raw_type!r}; expected one of {valid}.",
        )

    conf = _float_or_none(row, "confidence_score")
    if conf is None:
        conf = 1.0
    if conf < 0.0 or conf > 1.0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            f"confidence_score={conf} must be between 0.0 and 1.0.",
        )

    first_obs = _date_or_none(row, "first_observed")
    last_obs = _date_or_none(row, "last_observed")
    if _str(row, "first_observed") and first_obs is None:
        return ValidationResult.failure(QuarantineReason.INVALID_DATE, "Invalid first_observed date.")
    if _str(row, "last_observed") and last_obs is None:
        return ValidationResult.failure(QuarantineReason.INVALID_DATE, "Invalid last_observed date.")

    lo, hi = min(va, vb), max(va, vb)
    if seen_pairs is not None:
        key = (lo, hi, rtype.value)
        if key in seen_pairs:
            return ValidationResult.failure(
                QuarantineReason.DUPLICATE_BID_ID,
                f"Duplicate relationship ({lo}, {hi}, {rtype.value}) in batch.",
            )
        seen_pairs.add(key)

    return ValidationResult.success({
        "vendor_a_id": lo,
        "vendor_b_id": hi,
        "relationship_type": rtype,
        "confidence_score": round(conf, 4),
        "first_observed": first_obs.date() if first_obs else None,
        "last_observed": last_obs.date() if last_obs else None,
    })


def validate_historical_award_row(row: dict[str, Any]) -> ValidationResult:
    """Validate a historical procurement award row (GeBIZ-compatible)."""
    title = _str(row, "title") or _str(row, "tender_description")
    if not title:
        return ValidationResult.failure(
            QuarantineReason.MISSING_TITLE,
            "Historical award row is missing 'title' (or 'tender_description').",
        )

    supplier = _str(row, "supplier_name") or _str(row, "vendor_name")
    if not supplier or supplier.lower() in ("awarded to no suppliers", "unknown", "n/a"):
        return ValidationResult.failure(
            QuarantineReason.MISSING_VENDOR_NAME,
            f"Historical award row has missing or invalid supplier_name: {supplier!r}.",
        )

    amt = _float_or_none(row, "awarded_amt")
    if amt is None:
        amt = _float_or_none(row, "bid_amount")
    if amt is None or amt <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"awarded_amt must be > 0 (got {row.get('awarded_amt') or row.get('bid_amount')!r}).",
        )

    raw_dt = _str(row, "award_date") or _str(row, "published_date")
    award_dt = _date_or_none(row, "award_date") or _date_or_none(row, "published_date")
    if raw_dt and award_dt is None:
        return ValidationResult.failure(
            QuarantineReason.INVALID_DATE,
            f"Could not parse award_date: {raw_dt!r}",
        )

    return ValidationResult.success({
        "tender_no": _str(row, "tender_no") or _str(row, "tender_id") or None,
        "title": title,
        "department": _str(row, "department") or _str(row, "agency") or "Unspecified",
        "category": _str(row, "category") or None,
        "supplier_name": supplier,
        "registration_number": _str(row, "registration_number") or None,
        "awarded_amt": amt,
        "currency": _str(row, "currency") or "USD",
        "award_date": award_dt,
    })


def validate_boq_row(row: dict[str, Any]) -> ValidationResult:
    """Validate a single BOQ item row (`tender_id` & `vendor_id` already resolved to ints)."""
    try:
        tender_id = int(row.get("tender_id", 0))
        vendor_id = int(row.get("vendor_id", 0))
    except (TypeError, ValueError):
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row tender_id and vendor_id must resolve to positive integers.",
        )
    if tender_id <= 0 or vendor_id <= 0:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row tender_id and vendor_id must be positive integers.",
        )

    item_code = _str(row, "item_code")
    item_desc = _str(row, "item_description") or _str(row, "description")
    if not item_code or not item_desc:
        return ValidationResult.failure(
            QuarantineReason.SCHEMA_ERROR,
            "BOQ row requires non-empty item_code and item_description.",
        )

    qty = _float_or_none(row, "quantity")
    if qty is None or qty <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ quantity must be > 0 (got {row.get('quantity')!r}).",
        )

    unit_price = _float_or_none(row, "unit_price")
    if unit_price is None or unit_price <= 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ unit_price must be > 0 (got {row.get('unit_price')!r}).",
        )

    benchmark_price = _float_or_none(row, "benchmark_price")
    if benchmark_price is not None and benchmark_price < 0:
        return ValidationResult.failure(
            QuarantineReason.NEGATIVE_AMOUNT,
            f"BOQ benchmark_price cannot be negative (got {benchmark_price}).",
        )

    total_amount = _float_or_none(row, "total_amount")
    if total_amount is None:
        total_amount = round(qty * unit_price, 2)

    return ValidationResult.success({
        "tender_id": tender_id,
        "vendor_id": vendor_id,
        "item_code": item_code,
        "item_description": item_desc,
        "quantity": qty,
        "unit": _str(row, "unit") or None,
        "unit_price": unit_price,
        "benchmark_price": benchmark_price,
        "total_amount": total_amount,
        "currency": _str(row, "currency") or "INR",
    })
