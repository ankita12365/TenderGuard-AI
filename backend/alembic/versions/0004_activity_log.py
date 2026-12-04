"""Create activity_logs table

Revision ID: 0004
Revises: 0003
Create Date: 2026-09-01
"""
from __future__ import annotations
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "activity_logs",
        sa.Column("id",         sa.Integer(),  primary_key=True),
        sa.Column("actor",      sa.String(200), nullable=False, server_default="system"),
        sa.Column("action",     sa.String(100), nullable=False),
        sa.Column("category",   sa.String(50),  nullable=True),
        sa.Column("detail",     sa.Text(),      nullable=True),
        sa.Column("ip_address", sa.String(60),  nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_activity_logs_id",         "activity_logs", ["id"],         unique=False)
    op.create_index("ix_activity_logs_action",     "activity_logs", ["action"],     unique=False)
    op.create_index("ix_activity_logs_category",   "activity_logs", ["category"],   unique=False)
    op.create_index("ix_activity_logs_created_at", "activity_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("activity_logs")
