"""
Vendor — a company or individual that submits bids on tenders.

directors is stored as a JSONB-compatible Text column (JSON array of strings)
so it works on plain PostgreSQL without requiring the JSONB column type
to be specified in the ORM (SQLAlchemy will treat it as Text; the application
layer serialises/deserialises).
"""
from __future__ import annotations

import enum
from datetime import date

from sqlalchemy import (
    Column, Integer, String, Text, Date, DateTime, Boolean,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Vendor(Base):
    __tablename__ = "vendors"

    id                  = Column(Integer, primary_key=True, index=True)

    # ── Core spec fields ──────────────────────────────────────────────────
    name                = Column(String(500), nullable=False, index=True)
    registration_number = Column(String(100), unique=True, nullable=False, index=True)
    address             = Column(Text, nullable=True)
    incorporation_date  = Column(Date, nullable=True)
    # JSON array of director names, e.g. '["Alice Smith", "Bob Jones"]'
    directors           = Column(Text, nullable=True)
    contact_email       = Column(String(320), nullable=True)

    # ── Provenance ────────────────────────────────────────────────────────
    source              = Column(String(30), nullable=True)   # 'synthetic' | 'kaggle_real'

    # ── Audit timestamps ──────────────────────────────────────────────────
    created_at          = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ─────────────────────────────────────────────────────
    bids                = relationship("Bid", back_populates="vendor", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Vendor id={self.id} name={self.name!r} reg={self.registration_number!r}>"
