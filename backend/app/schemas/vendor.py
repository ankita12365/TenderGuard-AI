"""
Pydantic schemas for the Vendor resource.

directors is transported as a plain Python list[str]; the ORM layer
serialises it to/from a JSON string in the Text column.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Shared base
# ---------------------------------------------------------------------------

class VendorBase(BaseModel):
    name:                str  = Field(..., min_length=1, max_length=500)
    registration_number: str  = Field(..., min_length=1, max_length=100)
    address:             Optional[str]  = None
    incorporation_date:  Optional[date] = None
    directors:           list[str]      = Field(default_factory=list)
    contact_email:       Optional[str]  = Field(None, max_length=320)

    @field_validator("directors", mode="before")
    @classmethod
    def parse_directors(cls, v: object) -> list[str]:
        """Accept either a list[str] or a JSON-encoded string from the DB."""
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except (json.JSONDecodeError, ValueError):
                # Treat a bare string as a single-element list
                return [v]
        if v is None:
            return []
        return v  # type: ignore[return-value]

    @field_validator("contact_email", mode="before")
    @classmethod
    def normalise_email(cls, v: object) -> Optional[str]:
        if v == "" or v is None:
            return None
        return str(v).strip().lower()


# ---------------------------------------------------------------------------
# Create / Update
# ---------------------------------------------------------------------------

class VendorCreate(VendorBase):
    pass


class VendorUpdate(BaseModel):
    name:               Optional[str]       = Field(None, min_length=1, max_length=500)
    address:            Optional[str]       = None
    incorporation_date: Optional[date]      = None
    directors:          Optional[list[str]] = None
    contact_email:      Optional[str]       = Field(None, max_length=320)


# ---------------------------------------------------------------------------
# Read response
# ---------------------------------------------------------------------------

class VendorRead(VendorBase):
    id:         int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
