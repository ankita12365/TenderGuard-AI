"""Add composite performance indexes for hot scoring, analytics, and graph queries.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op


revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_bids_tender_vendor", "bids", ["tender_id", "vendor_id"], unique=False, if_not_exists=True)
    op.create_index("ix_bids_vendor_winner", "bids", ["vendor_id", "is_winner"], unique=False, if_not_exists=True)
    op.create_index("ix_ra_tender_id_desc", "risk_assessments", ["tender_id", "id"], unique=False, if_not_exists=True)
    op.create_index("ix_ra_review_status", "risk_assessments", ["review_status"], unique=False, if_not_exists=True)
    op.create_index("ix_tenders_cat_dept_status", "tenders", ["category", "department", "status"], unique=False, if_not_exists=True)
    op.create_index("ix_tenders_published_date", "tenders", ["published_date"], unique=False, if_not_exists=True)
    op.create_index("ix_vrel_a_b", "vendor_relationships", ["vendor_a_id", "vendor_b_id"], unique=False, if_not_exists=True)
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"], unique=False, if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_timestamp", table_name="audit_logs", if_exists=True)
    op.drop_index("ix_vrel_a_b", table_name="vendor_relationships", if_exists=True)
    op.drop_index("ix_tenders_published_date", table_name="tenders", if_exists=True)
    op.drop_index("ix_tenders_cat_dept_status", table_name="tenders", if_exists=True)
    op.drop_index("ix_ra_review_status", table_name="risk_assessments", if_exists=True)
    op.drop_index("ix_ra_tender_id_desc", table_name="risk_assessments", if_exists=True)
    op.drop_index("ix_bids_vendor_winner", table_name="bids", if_exists=True)
    op.drop_index("ix_bids_tender_vendor", table_name="bids", if_exists=True)
