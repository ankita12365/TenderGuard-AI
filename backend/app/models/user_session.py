"""
UserSession model — Server-side session tracking for HttpOnly cookies and Bearer JWTs.
"""
from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class UserSession(Base):
    __tablename__ = "user_sessions"

    id           = Column(Integer, primary_key=True, index=True)
    session_id   = Column(String(64), unique=True, nullable=False, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_email   = Column(String(320), nullable=False, index=True)
    ip_address   = Column(String(64), nullable=True)
    user_agent   = Column(String(512), nullable=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at   = Column(DateTime(timezone=True), nullable=False)
    revoked_at   = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<UserSession id={self.id} sid={self.session_id!r} email={self.user_email!r}>"
