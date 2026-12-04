"""
Unit tests for app.services.validators

All tests run without a database — the validators operate purely on dicts
and return ValidationResult objects.

Run with:
    pytest tests/test_validators.py -v
"""
from __future__ import annotations

import pytest

from app.models.quarantine import QuarantineReason
from app.services.validators import (
    ValidationResult,
    validate_bid_row,
    validate_tender_row,
    validate_vendor_row,
)


# ===========================================================================
# Fixtures — minimal valid row dicts
# ===========================================================================

@pytest.fixture
def valid_tender():
    return {
        "title":           "Road Rehabilitation Phase 3",
        "department":      "Ministry of Infrastructure",
        "estimated_value": "5000000",
        "currency":        "USD",
        "published_date":  "2024-01-15",
        "deadline":        "2024-03-01",
        "category":        "construction",
        "description":     "Rehabilitate 120 km of highway.",
        "status":          "open",
    }


@pytest.fixture
def valid_bid():
    return {
        "tender_id":       "1",
        "vendor_id":       "2",
        "bid_amount":      "4800000",
        "submission_date": "2024-02-20",
        "is_winner":       "false",
        "technical_score": "85.5",
        "financial_score": "78.0",
    }


@pytest.fixture
def valid_vendor():
    return {
        "name":                "Acme Construction Ltd",
        "registration_number": "REG-AC1234",
        "address":             "123 Builder St, Metropolis",
        "incorporation_date":  "2005-06-01",
        "directors":           "Alice Smith, Bob Jones",
        "contact_email":       "info@acme.example.com",
    }


# ===========================================================================
# validate_tender_row
# ===========================================================================

class TestValidateTenderRow:

    def test_valid_row_returns_ok(self, valid_tender):
        result = validate_tender_row(valid_tender)
        assert result.ok is True
        assert result.data is not None
        assert result.data.title == "Road Rehabilitation Phase 3"

    def test_missing_title_quarantined(self, valid_tender):
        valid_tender["title"] = ""
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.MISSING_TITLE

    def test_none_title_quarantined(self, valid_tender):
        valid_tender["title"] = None
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.MISSING_TITLE

    def test_negative_estimated_value_quarantined(self, valid_tender):
        valid_tender["estimated_value"] = "-500"
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.NEGATIVE_AMOUNT

    def test_zero_estimated_value_is_valid(self, valid_tender):
        valid_tender["estimated_value"] = "0"
        result = validate_tender_row(valid_tender)
        assert result.ok is True

    def test_missing_estimated_value_is_valid(self, valid_tender):
        valid_tender["estimated_value"] = None
        result = validate_tender_row(valid_tender)
        assert result.ok is True
        assert result.data.estimated_value is None

    def test_invalid_deadline_format_quarantined(self, valid_tender):
        valid_tender["deadline"] = "not-a-date"
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.INVALID_DATE

    def test_deadline_before_published_quarantined(self, valid_tender):
        valid_tender["published_date"] = "2024-05-01"
        valid_tender["deadline"]       = "2024-04-01"
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.INVALID_DATE
        assert "before published_date" in result.reason_detail

    def test_deadline_same_day_as_published_is_valid(self, valid_tender):
        valid_tender["published_date"] = "2024-03-01"
        valid_tender["deadline"]       = "2024-03-01"
        result = validate_tender_row(valid_tender)
        assert result.ok is True

    def test_missing_deadline_is_valid(self, valid_tender):
        valid_tender["deadline"] = None
        result = validate_tender_row(valid_tender)
        assert result.ok is True

    def test_duplicate_title_in_batch_quarantined(self, valid_tender):
        seen: set[str] = set()
        result1 = validate_tender_row(valid_tender.copy(), seen)
        result2 = validate_tender_row(valid_tender.copy(), seen)
        assert result1.ok is True
        assert result2.ok is False
        assert result2.reason == QuarantineReason.DUPLICATE_TENDER_REF

    def test_case_insensitive_title_dedup(self, valid_tender):
        seen: set[str] = set()
        r1 = validate_tender_row({**valid_tender, "title": "Road Rehab"}, seen)
        r2 = validate_tender_row({**valid_tender, "title": "ROAD REHAB"}, seen)
        assert r1.ok is True
        assert r2.ok is False

    def test_date_formats_accepted(self, valid_tender):
        for fmt in ("2024-03-15", "15/03/2024", "15-03-2024"):
            row = {**valid_tender, "published_date": fmt, "deadline": None}
            result = validate_tender_row(row)
            assert result.ok is True, f"Format {fmt!r} should be accepted"

    def test_invalid_status_defaults_gracefully(self, valid_tender):
        # TenderStatus enum rejects unknown values — Pydantic should catch it
        valid_tender["status"] = "unknown_status"
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.SCHEMA_ERROR

    def test_whitespace_only_title_quarantined(self, valid_tender):
        valid_tender["title"] = "   "
        result = validate_tender_row(valid_tender)
        assert result.ok is False
        assert result.reason == QuarantineReason.MISSING_TITLE


# ===========================================================================
# validate_bid_row
# ===========================================================================

class TestValidateBidRow:

    def test_valid_row_returns_ok(self, valid_bid):
        result = validate_bid_row(valid_bid)
        assert result.ok is True
        assert result.data.bid_amount == 4_800_000.0

    def test_negative_bid_amount_quarantined(self, valid_bid):
        valid_bid["bid_amount"] = "-100"
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.NEGATIVE_AMOUNT

    def test_zero_bid_amount_quarantined(self, valid_bid):
        valid_bid["bid_amount"] = "0"
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.NEGATIVE_AMOUNT

    def test_missing_bid_amount_quarantined(self, valid_bid):
        valid_bid["bid_amount"] = None
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.SCHEMA_ERROR

    def test_non_numeric_bid_amount_quarantined(self, valid_bid):
        valid_bid["bid_amount"] = "two million"
        result = validate_bid_row(valid_bid)
        assert result.ok is False

    def test_invalid_tender_id_quarantined(self, valid_bid):
        valid_bid["tender_id"] = "0"
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.SCHEMA_ERROR

    def test_non_integer_tender_id_quarantined(self, valid_bid):
        valid_bid["tender_id"] = "abc"
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.SCHEMA_ERROR

    def test_duplicate_tender_vendor_pair_quarantined(self, valid_bid):
        seen: set[tuple] = set()
        r1 = validate_bid_row(valid_bid.copy(), seen)
        r2 = validate_bid_row(valid_bid.copy(), seen)
        assert r1.ok is True
        assert r2.ok is False
        assert r2.reason == QuarantineReason.DUPLICATE_BID_ID

    def test_different_vendors_same_tender_both_accepted(self, valid_bid):
        seen: set[tuple] = set()
        bid_a = {**valid_bid, "vendor_id": "10"}
        bid_b = {**valid_bid, "vendor_id": "11"}
        assert validate_bid_row(bid_a, seen).ok is True
        assert validate_bid_row(bid_b, seen).ok is True

    def test_invalid_submission_date_quarantined(self, valid_bid):
        valid_bid["submission_date"] = "not-a-date"
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.INVALID_DATE

    def test_missing_submission_date_is_valid(self, valid_bid):
        valid_bid["submission_date"] = None
        result = validate_bid_row(valid_bid)
        assert result.ok is True
        assert result.data.submission_date is None

    def test_is_winner_truthy_values_accepted(self, valid_bid):
        for val in ("1", "true", "True", "YES", "y"):
            result = validate_bid_row({**valid_bid, "is_winner": val})
            assert result.ok is True
            assert result.data.is_winner is True, f"is_winner={val!r} should be True"

    def test_scores_within_range(self, valid_bid):
        valid_bid["technical_score"] = "101"   # above max
        result = validate_bid_row(valid_bid)
        assert result.ok is False
        assert result.reason == QuarantineReason.SCHEMA_ERROR


# ===========================================================================
# validate_vendor_row
# ===========================================================================

class TestValidateVendorRow:

    def test_valid_row_returns_ok(self, valid_vendor):
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert result.data.name == "Acme Construction Ltd"

    def test_missing_name_quarantined(self, valid_vendor):
        valid_vendor["name"] = ""
        result = validate_vendor_row(valid_vendor)
        assert result.ok is False
        assert result.reason == QuarantineReason.MISSING_VENDOR_NAME

    def test_none_name_quarantined(self, valid_vendor):
        valid_vendor["name"] = None
        result = validate_vendor_row(valid_vendor)
        assert result.ok is False
        assert result.reason == QuarantineReason.MISSING_VENDOR_NAME

    def test_missing_registration_number_quarantined(self, valid_vendor):
        valid_vendor["registration_number"] = ""
        result = validate_vendor_row(valid_vendor)
        assert result.ok is False
        assert result.reason == QuarantineReason.SCHEMA_ERROR

    def test_invalid_email_quarantined(self, valid_vendor):
        valid_vendor["contact_email"] = "not-an-email"
        result = validate_vendor_row(valid_vendor)
        assert result.ok is False
        assert result.reason == QuarantineReason.INVALID_EMAIL

    def test_empty_email_is_valid(self, valid_vendor):
        valid_vendor["contact_email"] = ""
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert result.data.contact_email is None

    def test_none_email_is_valid(self, valid_vendor):
        valid_vendor["contact_email"] = None
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True

    def test_duplicate_registration_in_batch_quarantined(self, valid_vendor):
        seen: set[str] = set()
        r1 = validate_vendor_row(valid_vendor.copy(), seen)
        r2 = validate_vendor_row(valid_vendor.copy(), seen)
        assert r1.ok is True
        assert r2.ok is False

    def test_registration_dedup_case_insensitive(self, valid_vendor):
        seen: set[str] = set()
        r1 = validate_vendor_row({**valid_vendor, "registration_number": "reg-abc"}, seen)
        r2 = validate_vendor_row({**valid_vendor, "registration_number": "REG-ABC"}, seen)
        assert r1.ok is True
        assert r2.ok is False

    def test_directors_comma_string_parsed(self, valid_vendor):
        valid_vendor["directors"] = "Alice Smith, Bob Jones, Carol White"
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert len(result.data.directors) == 3
        assert "Alice Smith" in result.data.directors

    def test_directors_json_array_parsed(self, valid_vendor):
        import json
        valid_vendor["directors"] = json.dumps(["Alice Smith", "Bob Jones"])
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert result.data.directors == ["Alice Smith", "Bob Jones"]

    def test_directors_list_passed_through(self, valid_vendor):
        valid_vendor["directors"] = ["Alice", "Bob"]
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert result.data.directors == ["Alice", "Bob"]

    def test_missing_directors_defaults_to_empty(self, valid_vendor):
        valid_vendor.pop("directors", None)
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert result.data.directors == []

    def test_invalid_incorporation_date_quarantined(self, valid_vendor):
        valid_vendor["incorporation_date"] = "not-a-date"
        result = validate_vendor_row(valid_vendor)
        assert result.ok is False
        assert result.reason == QuarantineReason.INVALID_DATE

    def test_missing_incorporation_date_is_valid(self, valid_vendor):
        valid_vendor["incorporation_date"] = None
        result = validate_vendor_row(valid_vendor)
        assert result.ok is True
        assert result.data.incorporation_date is None


# ===========================================================================
# ValidationResult helper methods
# ===========================================================================

class TestValidationResult:

    def test_success_factory(self):
        r = ValidationResult.success("some_data")
        assert r.ok is True
        assert r.data == "some_data"
        assert r.reason is None

    def test_failure_factory(self):
        r = ValidationResult.failure(QuarantineReason.OTHER, "test detail")
        assert r.ok is False
        assert r.data is None
        assert r.reason == QuarantineReason.OTHER
        assert r.reason_detail == "test detail"
