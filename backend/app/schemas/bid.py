"""
Pydantic schemas for the Bid resource.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Shared base
# ---------------------------------------------------------------------------

class BidBase(BaseModel):
    tender_id:       int
    vendor_id:       int
    bid_amount:      float  = Field(..., gt=0, description="Must be a positive value")
    submission_date: Optional[datetime] = None
    is_winner:       bool   = False
    technical_score: Optional[float] = Field(None, ge=0, le=100)
    financial_score: Optional[float] = Field(None, ge=0, le=100)

    @field_validator("bid_amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("bid_amount must be greater than zero")
        return v


# ---------------------------------------------------------------------------
# Create / Update
# ---------------------------------------------------------------------------

class BidCreate(BidBase):
    pass


class BidUpdate(BaseModel):
    bid_amount:      Optional[float]    = Field(None, gt=0)
    submission_date: Optional[datetime] = None
    is_winner:       Optional[bool]     = None
    technical_score: Optional[float]    = Field(None, ge=0, le=100)
    financial_score: Optional[float]    = Field(None, ge=0, le=100)


# ---------------------------------------------------------------------------
# Read response
# ---------------------------------------------------------------------------

class BidRead(BidBase):
    id:         int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
