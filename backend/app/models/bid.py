"""
Bid — a vendor's submission against a specific Tender.
"""
from __future__ import annotations

from sqlalchemy import (
    Column, Integer, Float, Boolean, DateTime, ForeignKey, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Bid(Base):
    __tablename__ = "bids"

    __table_args__ = (
        # One vendor submits at most one bid per tender
        UniqueConstraint("tender_id", "vendor_id", name="uq_bid_tender_vendor"),
    )

    id               = Column(Integer, primary_key=True, index=True)

    # ── Spec fields ───────────────────────────────────────────────────────
    tender_id         = Column(Integer, ForeignKey("tenders.id",  ondelete="CASCADE"), nullable=False, index=True)
    vendor_id         = Column(Integer, ForeignKey("vendors.id",  ondelete="CASCADE"), nullable=False, index=True)
    bid_amount        = Column(Float,   nullable=False)
    submission_date   = Column(DateTime(timezone=True), nullable=True)
    is_winner         = Column(Boolean, default=False, nullable=False)
    technical_score   = Column(Float,   nullable=True)   # 0–100
    financial_score   = Column(Float,   nullable=True)   # 0–100

    # ── Provenance + ground-truth labels ─────────────────────────────────
    source            = Column(String(30), nullable=True)   # 'synthetic' | 'kaggle_real'
    is_known_anomaly  = Column(Boolean, nullable=True, default=False)
    anomaly_type      = Column(String(30), nullable=True)   # 'price_outlier' | 'none' | …

    # ── Audit timestamps ──────────────────────────────────────────────────
    created_at        = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at        = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ─────────────────────────────────────────────────────
    tender            = relationship("Tender", back_populates="bids")
    vendor            = relationship("Vendor", back_populates="bids")

    def __repr__(self) -> str:
        return (
            f"<Bid id={self.id} tender={self.tender_id} "
            f"vendor={self.vendor_id} amount={self.bid_amount}>"
        )
