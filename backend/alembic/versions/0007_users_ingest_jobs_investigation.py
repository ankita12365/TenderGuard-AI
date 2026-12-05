"""Add users, ingest_jobs, and investigation workflow fields.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-05
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Users table for DB-backed auth
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("role", sa.String(30), nullable=False, server_default="admin"),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # 2. Ingest jobs table for Phase 3 persistent history, hashes, progress & rollback
    op.create_table(
        "ingest_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.String(64), nullable=False),
        sa.Column("filename", sa.String(300), nullable=False),
        sa.Column("sheet_type", sa.String(50), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("provenance", sa.String(40), nullable=False, server_default="user_upload"),
        sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("progress_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_tenders", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_vendors", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_bids", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_relationships", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quarantined_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ingested_tender_ids", sa.Text(), nullable=True),
        sa.Column("ingested_vendor_ids", sa.Text(), nullable=True),
        sa.Column("ingested_bid_ids", sa.Text(), nullable=True),
        sa.Column("ingested_relationship_ids", sa.Text(), nullable=True),
        sa.Column("quarantine_ids", sa.Text(), nullable=True),
        sa.Column("summary_json", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.String(200), nullable=False, server_default="system"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ingest_jobs_id", "ingest_jobs", ["id"])
    op.create_index("ix_ingest_jobs_batch_id", "ingest_jobs", ["batch_id"], unique=True)
    op.create_index("ix_ingest_jobs_file_hash", "ingest_jobs", ["file_hash"])

    # 3. Investigation workflow fields on risk_assessments
    op.alter_column("risk_assessments", "review_status", type_=sa.String(30), existing_type=sa.String(20))
    op.add_column("risk_assessments", sa.Column("priority", sa.String(20), nullable=True, server_default="medium"))
    op.add_column("risk_assessments", sa.Column("assigned_to", sa.String(200), nullable=True))
    op.add_column("risk_assessments", sa.Column("evidence_links", sa.Text(), nullable=True))
    op.add_column("risk_assessments", sa.Column("decision_rationale", sa.Text(), nullable=True))
    op.add_column("risk_assessments", sa.Column("decision_history", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("risk_assessments", "decision_history")
    op.drop_column("risk_assessments", "decision_rationale")
    op.drop_column("risk_assessments", "evidence_links")
    op.drop_column("risk_assessments", "assigned_to")
    op.drop_column("risk_assessments", "priority")
    op.alter_column("risk_assessments", "review_status", type_=sa.String(20), existing_type=sa.String(30))

    op.drop_index("ix_ingest_jobs_file_hash", table_name="ingest_jobs")
    op.drop_index("ix_ingest_jobs_batch_id", table_name="ingest_jobs")
    op.drop_index("ix_ingest_jobs_id", table_name="ingest_jobs")
    op.drop_table("ingest_jobs")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
