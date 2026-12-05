"""
Pydantic schemas for QuarantineRecord.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.quarantine import QuarantineReason, QuarantineStatus


# ---------------------------------------------------------------------------
# Read response (quarantine records are created internally by the ingestion
# pipeline; operators read them through the API and update their status)
# ---------------------------------------------------------------------------

class QuarantineRecordRead(BaseModel):
    id:            int
    source_file:   Optional[str]             = None
    source_row:    Optional[int]             = None
    entity_type:   str
    raw_data:      Any                        # presented as parsed JSON
    reason:        QuarantineReason
    reason_detail: Optional[str]             = None
    status:        QuarantineStatus
    created_at:    Optional[datetime]        = None
    resolved_at:   Optional[datetime]        = None

    @field_validator("raw_data", mode="before")
    @classmethod
    def parse_raw(cls, v: object) -> Any:
        """raw_data is stored as a JSON string; surface it as a dict."""
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, ValueError):
                return v
        return v

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Status update (PATCH /quarantine/{id})
# ---------------------------------------------------------------------------

class QuarantineStatusUpdate(BaseModel):
    status: QuarantineStatus


# ---------------------------------------------------------------------------
# Summary used in ingestion responses
# ---------------------------------------------------------------------------

class IngestSummary(BaseModel):
    """Returned by bulk ingestion endpoints to summarise the run."""
    source_file:            str
    total_rows:             int
    accepted_tenders:       int = 0
    accepted_bids:          int = 0
    accepted_vendors:       int = 0
    accepted_relationships: int = 0
    quarantined_rows:       int = 0
    quarantine_ids:         list[int] = Field(default_factory=list)
    errors:                 list[str] = Field(default_factory=list)
    analysis:               Optional[dict[str, Any]] = None
    activity_id:            Optional[int] = None
    batch_id:               Optional[str] = None
    file_hash:              Optional[str] = None
    provenance:             str = "user_upload"
    status:                 str = "completed"
    progress_pct:           float = 100.0
    duplicate_skipped:      bool = False


class IngestHistoryItem(BaseModel):
    id:                     int
    batch_id:               Optional[str] = None
    source_file:            str
    sheet:                  str
    file_hash:              Optional[str] = None
    provenance:             str = "user_upload"
    status:                 str = "completed"
    progress_pct:           float = 100.0
    total_rows:             int
    accepted_tenders:       int = 0
    accepted_bids:          int = 0
    accepted_vendors:       int = 0
    accepted_relationships: int = 0
    quarantined_rows:       int = 0
    quarantine_ids:         list[int] = Field(default_factory=list)
    analysis:               Optional[dict[str, Any]] = None
    created_at:             str
    actor:                  str = "system"


class IngestStatsResponse(BaseModel):
    total_uploads:      int
    cumulative_rows:    int
    accepted_tenders:   int
    accepted_bids:      int
    accepted_vendors:   int
    total_quarantined:  int
    overall_quality_pct: float
    last_upload_at:     Optional[str] = None

