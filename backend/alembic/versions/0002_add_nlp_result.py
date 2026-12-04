"""Add nlp_result column to tenders

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-31

Adds a nullable Text column `nlp_result` to the tenders table.
Stores a JSON object produced by the NLP extraction service:
  {vendor_names, amounts, dates, departments, summary}
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tenders",
        sa.Column("nlp_result", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tenders", "nlp_result")
