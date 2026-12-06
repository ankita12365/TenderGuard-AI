"""Add insufficient_data to riskcategory enum so insufficient data is never stored as low risk.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op


revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE riskcategory ADD VALUE IF NOT EXISTS 'insufficient_data'")


def downgrade() -> None:
    # PostgreSQL does not support removing an enum value in-place without recreating the type.
    pass
