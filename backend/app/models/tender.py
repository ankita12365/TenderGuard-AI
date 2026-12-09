"""Tender — core procurement record."""
from __future__ import annotations
import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Enum as SAEnum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class TenderStatus(str, enum.Enum):
    OPEN      = "open"
    CLOSED    = "closed"
    AWARDED   = "awarded"
    CANCELLED = "cancelled"


class TenderCategory(str, enum.Enum):
    CONSTRUCTION   = "construction"
    IT_SERVICES    = "it_services"
    CONSULTING     = "consulting"
    SUPPLIES       = "supplies"
    HEALTHCARE     = "healthcare"
    INFRASTRUCTURE = "infrastructure"
    EDUCATION      = "education"
    DEFENCE        = "defence"
    OTHER          = "other"


class Tender(Base):
    __tablename__ = "tenders"

    id                  = Column(Integer, primary_key=True, index=True)
    title               = Column(String(500), nullable=False, index=True)
    department          = Column(String(300), nullable=True, index=True)
    estimated_value     = Column(Float, nullable=True)
    currency            = Column(String(10), default="USD")
    published_date      = Column(DateTime(timezone=True), nullable=True)
    deadline            = Column(DateTime(timezone=True), nullable=True)
    category            = Column(
                            SAEnum(TenderCategory, name="tendercategory",
                                   values_callable=lambda x: [e.value for e in x]),
                            nullable=True,
                          )
    description         = Column(Text, nullable=True)
    source_document_url = Column(String(1000), nullable=True)
    status              = Column(
                            SAEnum(TenderStatus, name="tenderstatus",
                                   values_callable=lambda x: [e.value for e in x]),
                            default=TenderStatus.OPEN,
                            nullable=False,
                          )

    # ── Provenance ────────────────────────────────────────────────────────
    source              = Column(String(30), nullable=True, index=True)   # 'synthetic' | 'kaggle_real'

    # ── Ground-truth anomaly labels (set by augmentation script) ─────────
    is_known_anomaly    = Column(Boolean, nullable=True, default=False)
    anomaly_type        = Column(String(30), nullable=True)   # 'price_outlier'|'repeated_winner'|'vendor_collusion'|'none'

    # ── PDF ingestion ─────────────────────────────────────────────────────
    extracted_text      = Column(Text, nullable=True)
    extraction_method   = Column(String(50), nullable=True)

    # ── ML / risk fields ──────────────────────────────────────────────────
    risk_score          = Column(Float, nullable=True)
    nlp_summary         = Column(Text, nullable=True)
    nlp_result          = Column(Text, nullable=True)
    anomaly_flags       = Column(Text, nullable=True)

    # ── Lifecycle & Post-Award Execution (Feature 5) ──────────────────────
    award_amount        = Column(Float, nullable=True)
    final_cost          = Column(Float, nullable=True)
    amendment_count     = Column(Integer, nullable=True, default=0)
    completion_status   = Column(String(40), nullable=True)
    delay_days          = Column(Integer, nullable=True, default=0)

    # ── Audit timestamps ──────────────────────────────────────────────────
    created_at          = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ─────────────────────────────────────────────────────
    bids                = relationship("Bid", back_populates="tender", cascade="all, delete-orphan")
    boq_items           = relationship("BoqItem", back_populates="tender", cascade="all, delete-orphan")
    risk_assessments    = relationship("RiskAssessment", back_populates="tender", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Tender id={self.id} title={self.title!r:.40} status={self.status}>"
