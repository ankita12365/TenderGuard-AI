"""
RiskAssessment — ML-generated risk record for a Tender.

explanation_json stores a SHAP-style feature importance dict, e.g.:
  {"bid_spread": 0.42, "single_bid": 0.31, "deadline_rush": 0.18, ...}
"""
from __future__ import annotations

import enum

from sqlalchemy import (
    Column, Integer, Float, String, Text, DateTime, ForeignKey,
    Enum as SAEnum,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class RiskCategory(str, enum.Enum):
    LOW               = "low"
    MEDIUM            = "medium"
    HIGH              = "high"
    CRITICAL          = "critical"
    INSUFFICIENT_DATA = "insufficient_data"


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id              = Column(Integer, primary_key=True, index=True)

    # ── Spec fields ───────────────────────────────────────────────────────
    tender_id       = Column(Integer, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_score      = Column(Float, nullable=False)                 # 0.0–1.0
    risk_category   = Column(
                        SAEnum(RiskCategory, name="riskcategory",
                               values_callable=lambda x: [e.value for e in x]),
                        nullable=False,
                      )
    generated_at    = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    model_version    = Column(String(50), nullable=False, default="stub-0.1")
    explanation_json = Column(Text, nullable=True)                  # JSON object

    # ── Auditor workflow fields ────────────────────────────────────────────
    review_status      = Column(String(30), nullable=True)            # "pending"|"FLAGGED_FOR_AUDIT"|"UNDER_INVESTIGATION"|"CLEARED"|"ESCALATED_TO_ACB"|"DISMISSED"
    priority           = Column(String(20), nullable=True, default="medium")
    assigned_to        = Column(String(200), nullable=True)
    notes              = Column(Text, nullable=True)                  # auditor free-text notes (JSON array)
    evidence_links     = Column(Text, nullable=True)                  # JSON array of evidence references
    decision_rationale = Column(Text, nullable=True)
    decision_history   = Column(Text, nullable=True)                  # JSON array of audit decisions
    reviewed_at        = Column(DateTime(timezone=True), nullable=True)
    reviewed_by        = Column(String(200), nullable=True)

    # ── Relationships ─────────────────────────────────────────────────────
    tender           = relationship("Tender", back_populates="risk_assessments")

    def __repr__(self) -> str:
        return (
            f"<RiskAssessment id={self.id} tender={self.tender_id} "
            f"score={self.risk_score:.3f} category={self.risk_category}>"
        )
