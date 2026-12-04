"""Add review_status, notes, reviewed_at, reviewed_by to risk_assessments

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-01
"""
from __future__ import annotations
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("risk_assessments", sa.Column("review_status", sa.String(20), nullable=True))
    op.add_column("risk_assessments", sa.Column("notes",         sa.Text(),     nullable=True))
    op.add_column("risk_assessments", sa.Column("reviewed_at",   sa.DateTime(timezone=True), nullable=True))
    op.add_column("risk_assessments", sa.Column("reviewed_by",   sa.String(200), nullable=True))
    # Seed all existing rows with "pending"
    op.execute("UPDATE risk_assessments SET review_status = 'pending' WHERE review_status IS NULL")


def downgrade() -> None:
    op.drop_column("risk_assessments", "reviewed_by")
    op.drop_column("risk_assessments", "reviewed_at")
    op.drop_column("risk_assessments", "notes")
    op.drop_column("risk_assessments", "review_status")
