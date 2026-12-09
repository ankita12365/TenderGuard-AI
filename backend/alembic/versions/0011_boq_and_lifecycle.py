"""Add boq_items table and tender post-award lifecycle fields.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "boq_items",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("tender_id", sa.Integer(), sa.ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vendor_id", sa.Integer(), sa.ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_code", sa.String(length=80), nullable=False),
        sa.Column("item_description", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("unit_price", sa.Float(), nullable=False),
        sa.Column("benchmark_price", sa.Float(), nullable=True),
        sa.Column("total_amount", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="INR"),
        sa.Column("source", sa.String(length=40), nullable=True, server_default="user_upload"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_boq_items_id", "boq_items", ["id"], unique=False)
    op.create_index("ix_boq_items_tender_id", "boq_items", ["tender_id"], unique=False)
    op.create_index("ix_boq_items_vendor_id", "boq_items", ["vendor_id"], unique=False)
    op.create_index("ix_boq_items_tender_vendor", "boq_items", ["tender_id", "vendor_id"], unique=False)

    op.add_column("tenders", sa.Column("award_amount", sa.Float(), nullable=True))
    op.add_column("tenders", sa.Column("final_cost", sa.Float(), nullable=True))
    op.add_column("tenders", sa.Column("amendment_count", sa.Integer(), nullable=True, server_default="0"))
    op.add_column("tenders", sa.Column("completion_status", sa.String(length=40), nullable=True))
    op.add_column("tenders", sa.Column("delay_days", sa.Integer(), nullable=True, server_default="0"))


def downgrade() -> None:
    op.drop_column("tenders", "delay_days")
    op.drop_column("tenders", "completion_status")
    op.drop_column("tenders", "amendment_count")
    op.drop_column("tenders", "final_cost")
    op.drop_column("tenders", "award_amount")

    op.drop_index("ix_boq_items_tender_vendor", table_name="boq_items")
    op.drop_index("ix_boq_items_vendor_id", table_name="boq_items")
    op.drop_index("ix_boq_items_tender_id", table_name="boq_items")
    op.drop_index("ix_boq_items_id", table_name="boq_items")
    op.drop_table("boq_items")
