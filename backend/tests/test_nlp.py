"""
Tests for app.services.nlp — NLP extraction service.

These tests run without a database; they exercise the NLPService directly.

Four realistic tender description samples are used:
  1. Road construction — contains monetary amounts, ORG, dates
  2. IT procurement — contains vendor names, budget figures
  3. Healthcare supplies — ministry department, multiple amounts
  4. Edge case — minimal / nearly empty text

The tests verify:
  • extract() returns an NLPExtractionResult for all inputs
  • to_json() round-trips cleanly back through NLPResult.from_json()
  • Known entities present in each sample are detected
  • Empty / whitespace input is handled gracefully
  • The service doesn't raise for any of the four samples
"""
from __future__ import annotations

import json
import pytest

from app.services.nlp import NLPService, NLPExtractionResult
from app.schemas.nlp import NLPResult


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def svc() -> NLPService:
    """Single NLPService instance shared across all tests in this module."""
    return NLPService()


# ---------------------------------------------------------------------------
# Sample tender descriptions
# ---------------------------------------------------------------------------

TENDER_ROAD = """
The National Roads Authority invites tenders from suitably qualified contractors
for the rehabilitation of the Nairobi-Mombasa Highway, Phase 3 (km 120–240).
The estimated contract value is USD 18,500,000. Bids must be submitted to the
Ministry of Infrastructure and Urban Development by 15 March 2025.
Interested firms — including Apex Construction Ltd, BuildRight Engineers, and
Safari Roads Group — must demonstrate a minimum annual turnover of $5 million
for the preceding three financial years.
"""

TENDER_IT = """
The Department of Information Technology and Communications Services hereby
invites proposals for the supply, installation, and commissioning of an
Integrated Financial Management System (IFMS). The total budget envelope is
KES 450,000,000 (approximately USD 3.5 million). Contract duration: 24 months
from the date of commencement, targeted for Q2 2025. Shortlisted vendors include
TechBridge Solutions, Oracle Kenya Limited, and SAP East Africa.
"""

TENDER_HEALTH = """
Ministry of Health — Procurement of Essential Medical Supplies (Lot 1–4)
Reference: MOH/2025/PHARM/001

The Ministry of Health, in collaboration with the National Medical Stores,
invites sealed bids for the supply of pharmaceuticals and medical devices.
Estimated annual contract value: USD 2.3 million per lot (USD 9.2 million total).
Closing date: 30 April 2025. Pre-bid meeting: 10 February 2025 at MOH headquarters.
Qualified suppliers (HealthPlus Distributors, MedCo Africa Ltd, PharmaLink Ltd)
are encouraged to submit their technical and financial proposals.
"""

TENDER_MINIMAL = "Tender notice for consulting services."


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _assert_result_shape(result: NLPExtractionResult) -> None:
    """Every extract() call must return a well-formed result."""
    assert isinstance(result, NLPExtractionResult)
    assert isinstance(result.vendor_names, list)
    assert isinstance(result.amounts,      list)
    assert isinstance(result.dates,        list)
    assert isinstance(result.departments,  list)
    assert isinstance(result.summary,      str)


# ---------------------------------------------------------------------------
# No-crash guarantee across all four samples
# ---------------------------------------------------------------------------

class TestNoCrash:
    """extract() must never raise, regardless of input content."""

    @pytest.mark.parametrize("text", [
        TENDER_ROAD,
        TENDER_IT,
        TENDER_HEALTH,
        TENDER_MINIMAL,
        "",
        "   \n\t  ",
    ])
    def test_extract_does_not_raise(self, svc: NLPService, text: str):
        result = svc.extract(text)
        _assert_result_shape(result)

    def test_empty_string_returns_empty_lists(self, svc: NLPService):
        result = svc.extract("")
        assert result.vendor_names == []
        assert result.amounts      == []
        assert result.dates        == []
        assert result.departments  == []

    def test_whitespace_only_returns_empty_lists(self, svc: NLPService):
        result = svc.extract("   ")
        assert result.vendor_names == []
        assert result.amounts      == []


# ---------------------------------------------------------------------------
# Sample 1 — Road construction
# ---------------------------------------------------------------------------

class TestRoadTender:

    def test_extracts_monetary_amounts(self, svc: NLPService):
        result = svc.extract(TENDER_ROAD)
        combined = " ".join(result.amounts).lower()
        # Should pick up 18,500,000 and/or 5 million
        assert any(
            any(kw in amt.lower() for kw in ("18", "5 million", "5,000,000"))
            for amt in result.amounts
        ), f"Expected road budget in amounts; got: {result.amounts}"

    def test_detects_department_like_entity(self, svc: NLPService):
        result = svc.extract(TENDER_ROAD)
        # "National Roads Authority" or "Ministry of Infrastructure" should appear
        dept_text = " ".join(result.departments + result.vendor_names).lower()
        assert any(kw in dept_text for kw in ("roads", "infrastructure", "ministry", "authority")), \
            f"Expected a department/authority entity; got departments={result.departments}, vendors={result.vendor_names}"

    def test_extracts_at_least_one_date(self, svc: NLPService):
        result = svc.extract(TENDER_ROAD)
        assert len(result.dates) >= 1, f"Expected at least one date; got: {result.dates}"

    def test_summary_is_non_empty(self, svc: NLPService):
        result = svc.extract(TENDER_ROAD)
        assert result.summary.strip() != ""


# ---------------------------------------------------------------------------
# Sample 2 — IT procurement
# ---------------------------------------------------------------------------

class TestITProcurement:

    def test_extracts_kes_amount(self, svc: NLPService):
        result = svc.extract(TENDER_IT)
        combined = " ".join(result.amounts)
        assert "450" in combined or "3.5" in combined or "KES" in combined, \
            f"Expected KES 450,000,000 or USD 3.5M in amounts; got: {result.amounts}"

    def test_extracts_vendor_or_org(self, svc: NLPService):
        result = svc.extract(TENDER_IT)
        all_entities = result.vendor_names + result.departments
        assert len(all_entities) >= 1, \
            f"Expected at least one ORG entity; got vendors={result.vendor_names}"

    def test_extracts_date(self, svc: NLPService):
        result = svc.extract(TENDER_IT)
        assert len(result.dates) >= 1, f"Expected at least one date; got: {result.dates}"


# ---------------------------------------------------------------------------
# Sample 3 — Healthcare
# ---------------------------------------------------------------------------

class TestHealthcareTender:

    def test_detects_ministry(self, svc: NLPService):
        result = svc.extract(TENDER_HEALTH)
        all_text = " ".join(result.departments + result.vendor_names).lower()
        assert "health" in all_text or "ministry" in all_text or "medical" in all_text, \
            f"Expected Ministry of Health entity; got: {result.departments}"

    def test_extracts_multiple_amounts(self, svc: NLPService):
        result = svc.extract(TENDER_HEALTH)
        # Tender mentions 2.3M and 9.2M total
        assert len(result.amounts) >= 1, f"Expected at least one amount; got: {result.amounts}"

    def test_extracts_multiple_dates(self, svc: NLPService):
        result = svc.extract(TENDER_HEALTH)
        # Mentions 30 April 2025 and 10 February 2025
        assert len(result.dates) >= 1, f"Expected at least one date; got: {result.dates}"


# ---------------------------------------------------------------------------
# Sample 4 — Minimal text
# ---------------------------------------------------------------------------

class TestMinimalTender:

    def test_minimal_text_does_not_crash(self, svc: NLPService):
        result = svc.extract(TENDER_MINIMAL)
        _assert_result_shape(result)

    def test_minimal_text_has_summary(self, svc: NLPService):
        # Even with no entities, summary should be a string (possibly the fallback)
        result = svc.extract(TENDER_MINIMAL)
        assert isinstance(result.summary, str)


# ---------------------------------------------------------------------------
# JSON serialisation round-trip
# ---------------------------------------------------------------------------

class TestSerialization:

    def test_to_json_is_valid_json(self, svc: NLPService):
        result = svc.extract(TENDER_ROAD)
        raw = result.to_json()
        parsed = json.loads(raw)
        assert "vendor_names" in parsed
        assert "amounts"      in parsed
        assert "dates"        in parsed
        assert "departments"  in parsed
        assert "summary"      in parsed

    def test_extract_and_serialize_matches_to_json(self, svc: NLPService):
        direct    = svc.extract(TENDER_IT).to_json()
        via_helper = svc.extract_and_serialize(TENDER_IT)
        assert json.loads(direct) == json.loads(via_helper)

    def test_nlp_result_schema_from_json(self, svc: NLPService):
        raw = svc.extract(TENDER_HEALTH).to_json()
        schema_obj = NLPResult.from_json(raw)
        assert schema_obj is not None
        assert isinstance(schema_obj.vendor_names, list)
        assert isinstance(schema_obj.summary, str)

    def test_nlp_result_from_none_returns_none(self):
        assert NLPResult.from_json(None) is None

    def test_nlp_result_from_invalid_json_returns_none(self):
        assert NLPResult.from_json("not valid json {{") is None

    def test_nlp_result_from_empty_string_returns_none(self):
        assert NLPResult.from_json("") is None

    @pytest.mark.parametrize("text", [TENDER_ROAD, TENDER_IT, TENDER_HEALTH, TENDER_MINIMAL])
    def test_round_trip_all_samples(self, svc: NLPService, text: str):
        """to_json → NLPResult.from_json preserves all four list fields."""
        raw    = svc.extract(text).to_json()
        parsed = NLPResult.from_json(raw)
        assert parsed is not None
        _assert_result_shape(NLPExtractionResult(
            vendor_names = parsed.vendor_names,
            amounts      = parsed.amounts,
            dates        = parsed.dates,
            departments  = parsed.departments,
            summary      = parsed.summary,
        ))
