"""
BoqItem — Bill of Quantities item-level bid record for fine-grained pricing anomaly detection.
"""
from __future__ import annotations

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class BoqItem(Base):
    __tablename__ = "boq_items"

    id               = Column(Integer, primary_key=True, index=True)
    tender_id        = Column(Integer, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False, index=True)
    vendor_id        = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)
    item_code        = Column(String(80), nullable=False, index=True)
    item_description = Column(Text, nullable=False)
    quantity         = Column(Float, nullable=False, default=1.0)
    unit             = Column(String(40), nullable=True)
    unit_price       = Column(Float, nullable=False)
    benchmark_price  = Column(Float, nullable=True)
    total_amount     = Column(Float, nullable=True)
    currency         = Column(String(10), nullable=False, default="INR")
    source           = Column(String(40), nullable=True, default="user_upload")
    created_at       = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    tender = relationship("Tender", back_populates="boq_items")
    vendor = relationship("Vendor")

    def __repr__(self) -> str:
        return f"<BoqItem id={self.id} tender={self.tender_id} vendor={self.vendor_id} code={self.item_code!r}>"
