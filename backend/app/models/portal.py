"""
E-Procurement Lifecycle Models — Vendor Documents, Corrigenda, Clarifications, and Bid Evaluations.
"""
from __future__ import annotations
from sqlalchemy import Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class VendorDocument(Base):
    __tablename__ = "vendor_documents"

    id              = Column(Integer, primary_key=True, index=True)
    vendor_id       = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type        = Column(String(50), nullable=False)
    doc_name        = Column(String(255), nullable=False)
    file_path       = Column(String(500), nullable=False)
    file_hash       = Column(String(64), nullable=False)
    file_size_bytes = Column(Integer, default=0)
    mime_type       = Column(String(100), default="application/pdf")
    is_encrypted    = Column(Boolean, default=True, nullable=False)
    uploaded_at     = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class TenderCorrigendum(Base):
    __tablename__ = "tender_corrigenda"

    id                 = Column(Integer, primary_key=True, index=True)
    tender_id          = Column(Integer, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False, index=True)
    corrigendum_number = Column(Integer, nullable=False, default=1)
    title              = Column(String(300), nullable=False)
    description        = Column(Text, nullable=False)
    published_at       = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by         = Column(String(200), nullable=True)


class TenderClarification(Base):
    __tablename__ = "tender_clarifications"

    id          = Column(Integer, primary_key=True, index=True)
    tender_id   = Column(Integer, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False, index=True)
    vendor_id   = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)
    question    = Column(Text, nullable=False)
    answer      = Column(Text, nullable=True)
    is_public   = Column(Boolean, default=True, nullable=False)
    asked_at    = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    answered_at = Column(DateTime(timezone=True), nullable=True)
    answered_by = Column(String(200), nullable=True)


class BidEvaluation(Base):
    __tablename__ = "bid_evaluations"

    id              = Column(Integer, primary_key=True, index=True)
    bid_id          = Column(Integer, ForeignKey("bids.id", ondelete="CASCADE"), nullable=False, index=True)
    evaluator_name  = Column(String(200), nullable=False)
    technical_score = Column(Float, nullable=False)
    financial_score = Column(Float, nullable=True)
    comments        = Column(Text, nullable=True)
    evaluated_at    = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
