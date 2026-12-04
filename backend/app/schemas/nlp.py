"""
Pydantic schemas for NLP extraction results.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from pydantic import BaseModel, field_validator


class NLPResult(BaseModel):
    """
    Structured NLP extraction result stored on a Tender row.
    Transported as JSON text in the DB; surfaced as a typed object via API.
    """
    vendor_names: list[str] = []
    amounts:      list[str] = []
    dates:        list[str] = []
    departments:  list[str] = []
    summary:      str       = ""

    @classmethod
    def from_json(cls, raw: Optional[str]) -> Optional["NLPResult"]:
        """Parse a JSON string (from the DB column) into an NLPResult."""
        if not raw:
            return None
        try:
            return cls(**json.loads(raw))
        except (json.JSONDecodeError, TypeError, ValueError):
            return None

    model_config = {"from_attributes": True}


class TenderNLPResponse(BaseModel):
    """Response body for GET /tenders/{id}/nlp"""
    tender_id:  int
    nlp_result: Optional[NLPResult] = None
    message:    str = ""
