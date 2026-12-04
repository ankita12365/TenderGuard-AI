"""Add provenance + anomaly label columns to tenders, bids, vendors, vendor_relationships

Revision ID: 0005
Revises: 0004
Create Date: 2026-09-01
"""
from __future__ import annotations
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # tenders
    op.add_column("tenders", sa.Column("source",           sa.String(30),  nullable=True))
    op.add_column("tenders", sa.Column("is_known_anomaly", sa.Boolean(),   nullable=True, server_default="false"))
    op.add_column("tenders", sa.Column("anomaly_type",     sa.String(30),  nullable=True))
    op.create_index("ix_tenders_source",       "tenders", ["source"],           unique=False)
    op.create_index("ix_tenders_anomaly_type", "tenders", ["anomaly_type"],     unique=False)

    # bids
    op.add_column("bids", sa.Column("source",           sa.String(30), nullable=True))
    op.add_column("bids", sa.Column("is_known_anomaly", sa.Boolean(),  nullable=True, server_default="false"))
    op.add_column("bids", sa.Column("anomaly_type",     sa.String(30), nullable=True))

    # vendors
    op.add_column("vendors", sa.Column("source", sa.String(30), nullable=True))
    op.create_index("ix_vendors_source", "vendors", ["source"], unique=False)

    # vendor_relationships
    op.add_column("vendor_relationships", sa.Column("source",                  sa.String(30), nullable=True))
    op.add_column("vendor_relationships", sa.Column("ground_truth_collusive",  sa.Boolean(),  nullable=True, server_default="false"))


def downgrade() -> None:
    op.drop_column("vendor_relationships", "ground_truth_collusive")
    op.drop_column("vendor_relationships", "source")
    op.drop_index("ix_vendors_source", "vendors")
    op.drop_column("vendors", "source")
    op.drop_column("bids", "anomaly_type")
    op.drop_column("bids", "is_known_anomaly")
    op.drop_column("bids", "source")
    op.drop_index("ix_tenders_anomaly_type", "tenders")
    op.drop_index("ix_tenders_source",       "tenders")
    op.drop_column("tenders", "anomaly_type")
    op.drop_column("tenders", "is_known_anomaly")
    op.drop_column("tenders", "source")
