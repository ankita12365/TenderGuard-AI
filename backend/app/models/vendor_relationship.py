"""
VendorRelationship — graph edge between two vendors.

relationship_type captures the evidence that links the pair:
  shared_director      — both vendors share ≥1 named director
  shared_address       — registered at the same address
  shared_bank_account  — same bank account appeared in payment records
  co_bid_history       — consistently bid together on the same tenders
"""
from __future__ import annotations

import enum
from datetime import date

from sqlalchemy import (
    Column, Integer, Float, Date, DateTime, ForeignKey, String, Boolean,
    Enum as SAEnum, CheckConstraint, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class RelationshipType(str, enum.Enum):
    SHARED_DIRECTOR     = "shared_director"
    SHARED_ADDRESS      = "shared_address"
    SHARED_BANK_ACCOUNT = "shared_bank_account"
    CO_BID_HISTORY      = "co_bid_history"


class VendorRelationship(Base):
    __tablename__ = "vendor_relationships"

    __table_args__ = (
        # Prevent duplicate (a,b,type) edges
        UniqueConstraint("vendor_a_id", "vendor_b_id", "relationship_type",
                         name="uq_vendor_relationship"),
        # Prevent self-loops
        CheckConstraint("vendor_a_id <> vendor_b_id", name="ck_no_self_loop"),
    )

    id                  = Column(Integer, primary_key=True, index=True)

    # ── Spec fields ───────────────────────────────────────────────────────
    vendor_a_id         = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)
    vendor_b_id         = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type   = Column(
                            SAEnum(RelationshipType, name="relationshiptype",
                                   values_callable=lambda x: [e.value for e in x]),
                            nullable=False,
                          )
    confidence_score    = Column(Float, nullable=False, default=1.0)  # 0.0–1.0
    first_observed      = Column(Date, nullable=True)
    last_observed       = Column(Date, nullable=True)

    # ── Provenance + ground-truth labels ─────────────────────────────────
    source                  = Column(String(30), nullable=True)    # 'synthetic' | 'kaggle_real'
    ground_truth_collusive  = Column(Boolean, nullable=True, default=False)

    # ── Audit timestamps ──────────────────────────────────────────────────
    created_at          = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ─────────────────────────────────────────────────────
    vendor_a            = relationship("Vendor", foreign_keys=[vendor_a_id])
    vendor_b            = relationship("Vendor", foreign_keys=[vendor_b_id])

    def __repr__(self) -> str:
        return (
            f"<VendorRelationship id={self.id} "
            f"{self.vendor_a_id}↔{self.vendor_b_id} "
            f"type={self.relationship_type} conf={self.confidence_score:.2f}>"
        )
