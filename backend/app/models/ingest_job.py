"""
IngestJob model — Persistent upload tracking, file hashes, progress, and rollback.
"""
from __future__ import annotations

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class IngestJob(Base):
    __tablename__ = "ingest_jobs"

    id                       = Column(Integer, primary_key=True, index=True)
    batch_id                 = Column(String(64), unique=True, nullable=False, index=True)
    filename                 = Column(String(300), nullable=False)
    sheet_type               = Column(String(50), nullable=False)
    file_hash                = Column(String(64), nullable=False, index=True)
    file_size_bytes          = Column(Integer, nullable=False, default=0)
    provenance               = Column(String(40), nullable=False, default="user_upload")
    status                   = Column(String(30), nullable=False, default="pending")  # pending|processing|completed|failed|rolled_back
    progress_pct             = Column(Float, nullable=False, default=0.0)
    total_rows               = Column(Integer, nullable=False, default=0)
    processed_rows           = Column(Integer, nullable=False, default=0)
    accepted_tenders         = Column(Integer, nullable=False, default=0)
    accepted_vendors         = Column(Integer, nullable=False, default=0)
    accepted_bids            = Column(Integer, nullable=False, default=0)
    accepted_relationships   = Column(Integer, nullable=False, default=0)
    quarantined_rows         = Column(Integer, nullable=False, default=0)
    ingested_tender_ids      = Column(Text, nullable=True)        # JSON array
    ingested_vendor_ids      = Column(Text, nullable=True)        # JSON array
    ingested_bid_ids         = Column(Text, nullable=True)        # JSON array
    ingested_relationship_ids = Column(Text, nullable=True)       # JSON array
    quarantine_ids           = Column(Text, nullable=True)        # JSON array
    summary_json             = Column(Text, nullable=True)        # JSON analysis summary
    error_message            = Column(Text, nullable=True)
    uploaded_by              = Column(String(200), nullable=False, default="system")
    created_at               = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at             = Column(DateTime(timezone=True), nullable=True)
