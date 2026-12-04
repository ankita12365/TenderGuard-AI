"""
ActivityLog — lightweight append-only record of admin/system actions.

Distinct from AuditLog (which is the tamper-evident hash chain for
data mutations). ActivityLog is for high-level operational events:
uploads, reseeds, weight changes, scoring runs, login events.

This is the data source for the Admin "Audit Trail" page.
"""
from __future__ import annotations
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from app.core.database import Base


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id         = Column(Integer, primary_key=True, index=True)
    actor      = Column(String(200), nullable=False, default="system")
    action     = Column(String(100), nullable=False, index=True)   # "upload","score_batch","weight_change"…
    category   = Column(String(50),  nullable=True,  index=True)   # "ingestion","scoring","auth","config"
    detail     = Column(Text,        nullable=True)                # JSON string with action details
    ip_address = Column(String(60),  nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<ActivityLog id={self.id} action={self.action!r} actor={self.actor!r}>"
