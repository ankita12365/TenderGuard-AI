"""
AuditLog — Tamper-Evident SHA-256 Backward-Linked Cryptographic Blockchain Ledger.
"""
from __future__ import annotations
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from app.core.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id            = Column(Integer, primary_key=True, index=True)
    action        = Column(String(100), nullable=False, index=True)
    entity_type   = Column(String(100), nullable=False, index=True)
    entity_id     = Column(Integer, nullable=False, index=True)
    actor         = Column(String(200), nullable=True)
    detail        = Column(Text, nullable=True)
    timestamp     = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    previous_hash = Column(String(64), nullable=True)
    current_hash  = Column(String(64), nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} action={self.action} hash={self.current_hash[:8]}>"
