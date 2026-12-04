"""
Pydantic schemas for RiskAssessment.

explanation_json is transported as a plain dict; the ORM column stores it
as a JSON-encoded Text string.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.risk_assessment import RiskCategory


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _score_to_category(score: float) -> RiskCategory:
    """Derive a RiskCategory from a 0–1 float score."""
    if score >= 0.75:
        return RiskCategory.CRITICAL
    if score >= 0.50:
        return RiskCategory.HIGH
    if score >= 0.25:
        return RiskCategory.MEDIUM
    return RiskCategory.LOW


# ---------------------------------------------------------------------------
# Shared base
# ---------------------------------------------------------------------------

class RiskAssessmentBase(BaseModel):
    tender_id:        int
    risk_score:       float         = Field(..., ge=0.0, le=1.0)
    risk_category:    RiskCategory
    model_version:    str           = Field("stub-0.1", max_length=50)
    explanation_json: Optional[dict[str, Any]] = None

    @field_validator("explanation_json", mode="before")
    @classmethod
    def parse_explanation(cls, v: object) -> Optional[dict]:
        """Accept a JSON string (from DB) or a plain dict."""
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, ValueError):
                return None
        return v  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Create — auto-derive category if not supplied
# ---------------------------------------------------------------------------

class RiskAssessmentCreate(BaseModel):
    tender_id:        int
    risk_score:       float               = Field(..., ge=0.0, le=1.0)
    risk_category:    Optional[RiskCategory] = None   # auto-derived if None
    model_version:    str                 = Field("stub-0.1", max_length=50)
    explanation_json: Optional[dict[str, Any]] = None

    @field_validator("risk_category", mode="after")
    @classmethod
    def derive_category(cls, v: Optional[RiskCategory], info: Any) -> RiskCategory:
        if v is None:
            score = info.data.get("risk_score", 0.0)
            return _score_to_category(score)
        return v


# ---------------------------------------------------------------------------
# Read response
# ---------------------------------------------------------------------------

class RiskAssessmentRead(RiskAssessmentBase):
    id:           int
    generated_at: Optional[datetime] = None

    model_config = {
        "from_attributes":     True,
        "protected_namespaces": (),   # silence "model_version" namespace warning
    }
