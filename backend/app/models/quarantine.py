"""
QuarantineRecord — holds rows that failed ingestion validation.

Instead of silently dropping bad data, the ingestion pipeline writes
every rejected row here with a structured reason so operators can
inspect, correct, and re-ingest later.
"""
from __future__ import annotations

import enum

from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    Enum as SAEnum,
)
from sqlalchemy.sql import func

from app.core.database import Base


class QuarantineReason(str, enum.Enum):
    MISSING_VENDOR_NAME   = "missing_vendor_name"
    MISSING_TITLE         = "missing_title"
    NEGATIVE_AMOUNT       = "negative_amount"
    DUPLICATE_BID_ID      = "duplicate_bid_id"
    DUPLICATE_TENDER_REF  = "duplicate_tender_ref"
    INVALID_DATE          = "invalid_date"
    INVALID_EMAIL         = "invalid_email"
    SCHEMA_ERROR          = "schema_error"
    OTHER                 = "other"


class QuarantineStatus(str, enum.Enum):
    PENDING   = "pending"    # awaiting manual review
    RESOLVED  = "resolved"   # corrected and re-ingested
    REJECTED  = "rejected"   # permanently discarded


class QuarantineRecord(Base):
    __tablename__ = "quarantine_records"

    id              = Column(Integer, primary_key=True, index=True)

    # Source context
    source_file     = Column(String(500), nullable=True)            # filename that was ingested
    source_row      = Column(Integer, nullable=True)                # 0-based row index in the file
    entity_type     = Column(String(50), nullable=False)            # "tender" | "bid" | "vendor"
    raw_data        = Column(Text, nullable=False)                  # JSON of the offending row

    # Validation outcome
    reason          = Column(
                        SAEnum(QuarantineReason, name="quarantinereason",
                               values_callable=lambda x: [e.value for e in x]),
                        nullable=False,
                      )
    reason_detail   = Column(Text, nullable=True)                   # human-readable explanation
    status          = Column(
                        SAEnum(QuarantineStatus, name="quarantinestatus",
                               values_callable=lambda x: [e.value for e in x]),
                        default=QuarantineStatus.PENDING,
                        nullable=False,
                        index=True,
                      )

    # Audit timestamps
    created_at      = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at     = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return (
            f"<QuarantineRecord id={self.id} entity={self.entity_type} "
            f"reason={self.reason} status={self.status}>"
        )
