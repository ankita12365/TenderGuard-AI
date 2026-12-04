"""
Pydantic schemas for VendorRelationship.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.models.vendor_relationship import RelationshipType


# ---------------------------------------------------------------------------
# Shared base
# ---------------------------------------------------------------------------

class VendorRelationshipBase(BaseModel):
    vendor_a_id:       int
    vendor_b_id:       int
    relationship_type: RelationshipType
    confidence_score:  float = Field(1.0, ge=0.0, le=1.0)
    first_observed:    Optional[date] = None
    last_observed:     Optional[date] = None

    @model_validator(mode="after")
    def vendors_must_differ(self) -> "VendorRelationshipBase":
        if self.vendor_a_id == self.vendor_b_id:
            raise ValueError("vendor_a_id and vendor_b_id must be different")
        return self

    @model_validator(mode="after")
    def observed_dates_ordered(self) -> "VendorRelationshipBase":
        if (
            self.first_observed is not None
            and self.last_observed is not None
            and self.first_observed > self.last_observed
        ):
            raise ValueError("first_observed must not be later than last_observed")
        return self


# ---------------------------------------------------------------------------
# Create / Update
# ---------------------------------------------------------------------------

class VendorRelationshipCreate(VendorRelationshipBase):
    pass


class VendorRelationshipUpdate(BaseModel):
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    last_observed:    Optional[date]  = None


# ---------------------------------------------------------------------------
# Read response
# ---------------------------------------------------------------------------

class VendorRelationshipRead(VendorRelationshipBase):
    id:         int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
