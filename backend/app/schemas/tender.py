"""
Pydantic schemas for the Tender resource.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.tender import TenderStatus, TenderCategory


# ---------------------------------------------------------------------------
# Shared base
# ---------------------------------------------------------------------------

class TenderBase(BaseModel):
    title:               str             = Field(..., min_length=1, max_length=500)
    department:          Optional[str]   = Field(None, max_length=300)
    estimated_value:     Optional[float] = Field(None, ge=0)
    currency:            str             = Field("USD", max_length=10)
    published_date:      Optional[datetime] = None
    deadline:            Optional[datetime] = None
    category:            Optional[TenderCategory] = None
    description:         Optional[str]   = None
    source_document_url: Optional[str]   = Field(None, max_length=1000)
    status:              TenderStatus    = TenderStatus.OPEN

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, v: Any) -> Optional[TenderCategory]:
        if v is None or v == "":
            return None
        if isinstance(v, TenderCategory):
            return v
        s = str(v).strip().lower()
        try:
            return TenderCategory(s)
        except ValueError:
            pass

        # Domain aliases & friendly mappings
        if any(k in s for k in ["civil", "construction", "building", "renovation", "works", "work"]):
            return TenderCategory.CONSTRUCTION
        if any(k in s for k in ["infra", "road", "bridge", "sanitation", "maintenance", "drainage", "water"]):
            return TenderCategory.INFRASTRUCTURE
        if any(k in s for k in ["it", "software", "tech", "digital", "system", "hardware", "network", "cyber"]):
            return TenderCategory.IT_SERVICES
        if any(k in s for k in ["health", "med", "hospital", "pharma", "clinic", "doctor"]):
            return TenderCategory.HEALTHCARE
        if any(k in s for k in ["consult", "audit", "advisory", "legal", "study", "survey", "review"]):
            return TenderCategory.CONSULTING
        if any(k in s for k in ["supply", "supplies", "good", "goods", "equipment"]):
            return TenderCategory.SUPPLIES
        if any(k in s for k in ["edu", "school", "train", "teach", "university"]):
            return TenderCategory.EDUCATION
        if any(k in s for k in ["defence", "defense", "military", "security", "army"]):
            return TenderCategory.DEFENCE
        return TenderCategory.OTHER

    @field_validator("estimated_value")
    @classmethod
    def value_non_negative(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v < 0:
            raise ValueError("estimated_value must be non-negative")
        return v

    @field_validator("deadline", mode="after")
    @classmethod
    def deadline_after_published(cls, v: Optional[datetime], info: object) -> Optional[datetime]:
        # info.data may not have published_date yet if it failed; guard safely
        try:
            published = getattr(info, "data", {}).get("published_date")
            if v and published and v < published:
                raise ValueError("deadline must not be before published_date")
        except AttributeError:
            pass
        return v


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

class TenderCreate(TenderBase):
    pass


# ---------------------------------------------------------------------------
# Update (partial)
# ---------------------------------------------------------------------------

class TenderUpdate(BaseModel):
    title:           Optional[str]            = Field(None, min_length=1, max_length=500)
    department:      Optional[str]            = Field(None, max_length=300)
    estimated_value: Optional[float]          = Field(None, ge=0)
    deadline:        Optional[datetime]       = None
    category:        Optional[TenderCategory] = None
    description:     Optional[str]            = None
    status:          Optional[TenderStatus]   = None


# ---------------------------------------------------------------------------
# Read response — includes server-generated and pipeline-populated fields
# ---------------------------------------------------------------------------

class TenderRead(TenderBase):
    id:                 int
    extracted_text:     Optional[str]   = None
    extraction_method:  Optional[str]   = None
    risk_score:         Optional[float] = None
    nlp_summary:        Optional[str]   = None
    nlp_result:         Optional[Any]   = None   # parsed JSON dict surfaced as-is
    anomaly_flags:      Optional[str]   = None
    created_at:         Optional[datetime] = None
    updated_at:         Optional[datetime] = None

    @field_validator("nlp_result", mode="before")
    @classmethod
    def parse_nlp_result(cls, v: Any) -> Optional[dict]:
        """DB column is a JSON string; surface it as a dict for the API response."""
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, ValueError):
                return None
        return v

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Lightweight list item (used in paginated list responses)
# ---------------------------------------------------------------------------

class TenderListItem(BaseModel):
    id:              int
    title:           str
    department:      Optional[str]         = None
    estimated_value: Optional[float]       = None
    currency:        str
    category:        Optional[TenderCategory] = None
    deadline:        Optional[datetime]    = None
    status:          TenderStatus
    risk_score:      Optional[float]       = None
    created_at:      Optional[datetime]    = None

    model_config = {"from_attributes": True}
