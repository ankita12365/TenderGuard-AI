"""Initial schema — all core tables

Revision ID: 0001
Revises:
Create Date: 2026-08-31

Creates: vendors, tenders, bids, vendor_relationships,
         risk_assessments, audit_logs, quarantine_records

NOTE ON ENUM COLUMNS
--------------------
We use postgresql.ENUM(create_type=False) for all enum columns.
The enum types themselves are created via raw op.execute() calls at the
top of upgrade() using IF NOT EXISTS guards, so they are safe to run
multiple times.  The create_type=False flag tells SQLAlchemy NOT to emit
a second CREATE TYPE statement when processing op.create_table().
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

# revision identifiers
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Helpers — pre-built ENUM type objects (create_type=False) ────────────────

def _enum(*values, name: str):
    """Return a postgresql.ENUM that references an already-existing PG type."""
    return postgresql.ENUM(*values, name=name, create_type=False)


TENDERSTATUS     = _enum("open", "closed", "awarded", "cancelled",        name="tenderstatus")
TENDERCATEGORY   = _enum("construction", "it_services", "consulting",
                          "supplies", "healthcare", "infrastructure",
                          "education", "defence", "other",                 name="tendercategory")
RELATIONSHIPTYPE = _enum("shared_director", "shared_address",
                          "shared_bank_account", "co_bid_history",         name="relationshiptype")
RISKCATEGORY     = _enum("low", "medium", "high", "critical",              name="riskcategory")
QUARANTINEREASON = _enum("missing_vendor_name", "missing_title",
                          "negative_amount", "duplicate_bid_id",
                          "duplicate_tender_ref", "invalid_date",
                          "invalid_email", "schema_error", "other",        name="quarantinereason")
QUARANTINESTATUS = _enum("pending", "resolved", "rejected",                name="quarantinestatus")


def upgrade() -> None:
    conn = op.get_bind()

    # ── Create PG enum types (idempotent) ─────────────────────────────────
    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE tenderstatus AS ENUM ('open','closed','awarded','cancelled');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE tendercategory AS ENUM (
                'construction','it_services','consulting','supplies',
                'healthcare','infrastructure','education','defence','other');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE relationshiptype AS ENUM (
                'shared_director','shared_address',
                'shared_bank_account','co_bid_history');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE riskcategory AS ENUM ('low','medium','high','critical');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE quarantinereason AS ENUM (
                'missing_vendor_name','missing_title','negative_amount',
                'duplicate_bid_id','duplicate_tender_ref','invalid_date',
                'invalid_email','schema_error','other');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE quarantinestatus AS ENUM ('pending','resolved','rejected');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
    """))

    # ── vendors ───────────────────────────────────────────────────────────
    op.create_table(
        "vendors",
        sa.Column("id",                  sa.Integer(),    primary_key=True),
        sa.Column("name",                sa.String(500),  nullable=False),
        sa.Column("registration_number", sa.String(100),  nullable=False),
        sa.Column("address",             sa.Text(),       nullable=True),
        sa.Column("incorporation_date",  sa.Date(),       nullable=True),
        sa.Column("directors",           sa.Text(),       nullable=True),
        sa.Column("contact_email",       sa.String(320),  nullable=True),
        sa.Column("created_at",          sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",          sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_vendors_id",                  "vendors", ["id"],                  unique=False)
    op.create_index("ix_vendors_name",                "vendors", ["name"],                unique=False)
    op.create_index("ix_vendors_registration_number", "vendors", ["registration_number"], unique=True)

    # ── tenders ───────────────────────────────────────────────────────────
    op.create_table(
        "tenders",
        sa.Column("id",                  sa.Integer(),     primary_key=True),
        sa.Column("title",               sa.String(500),   nullable=False),
        sa.Column("department",          sa.String(300),   nullable=True),
        sa.Column("estimated_value",     sa.Float(),       nullable=True),
        sa.Column("currency",            sa.String(10),    server_default="USD"),
        sa.Column("published_date",      sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline",            sa.DateTime(timezone=True), nullable=True),
        sa.Column("category",            TENDERCATEGORY,   nullable=True),
        sa.Column("description",         sa.Text(),        nullable=True),
        sa.Column("source_document_url", sa.String(1000),  nullable=True),
        sa.Column("status",              TENDERSTATUS,     nullable=False, server_default="open"),
        sa.Column("extracted_text",      sa.Text(),        nullable=True),
        sa.Column("extraction_method",   sa.String(50),    nullable=True),
        sa.Column("risk_score",          sa.Float(),       nullable=True),
        sa.Column("nlp_summary",         sa.Text(),        nullable=True),
        sa.Column("anomaly_flags",       sa.Text(),        nullable=True),
        sa.Column("created_at",          sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",          sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_tenders_id",         "tenders", ["id"],         unique=False)
    op.create_index("ix_tenders_title",      "tenders", ["title"],      unique=False)
    op.create_index("ix_tenders_department", "tenders", ["department"], unique=False)

    # ── bids ──────────────────────────────────────────────────────────────
    op.create_table(
        "bids",
        sa.Column("id",              sa.Integer(), primary_key=True),
        sa.Column("tender_id",       sa.Integer(), sa.ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vendor_id",       sa.Integer(), sa.ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("bid_amount",      sa.Float(),   nullable=False),
        sa.Column("submission_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_winner",       sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("technical_score", sa.Float(),   nullable=True),
        sa.Column("financial_score", sa.Float(),   nullable=True),
        sa.Column("created_at",      sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",      sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tender_id", "vendor_id", name="uq_bid_tender_vendor"),
    )
    op.create_index("ix_bids_id",        "bids", ["id"],        unique=False)
    op.create_index("ix_bids_tender_id", "bids", ["tender_id"], unique=False)
    op.create_index("ix_bids_vendor_id", "bids", ["vendor_id"], unique=False)

    # ── vendor_relationships ──────────────────────────────────────────────
    op.create_table(
        "vendor_relationships",
        sa.Column("id",                sa.Integer(), primary_key=True),
        sa.Column("vendor_a_id",       sa.Integer(), sa.ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vendor_b_id",       sa.Integer(), sa.ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_type", RELATIONSHIPTYPE, nullable=False),
        sa.Column("confidence_score",  sa.Float(),   nullable=False, server_default="1.0"),
        sa.Column("first_observed",    sa.Date(),    nullable=True),
        sa.Column("last_observed",     sa.Date(),    nullable=True),
        sa.Column("created_at",        sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",        sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("vendor_a_id", "vendor_b_id", "relationship_type",
                            name="uq_vendor_relationship"),
        sa.CheckConstraint("vendor_a_id <> vendor_b_id", name="ck_no_self_loop"),
    )
    op.create_index("ix_vendor_relationships_id",          "vendor_relationships", ["id"],          unique=False)
    op.create_index("ix_vendor_relationships_vendor_a_id", "vendor_relationships", ["vendor_a_id"], unique=False)
    op.create_index("ix_vendor_relationships_vendor_b_id", "vendor_relationships", ["vendor_b_id"], unique=False)

    # ── risk_assessments ──────────────────────────────────────────────────
    op.create_table(
        "risk_assessments",
        sa.Column("id",               sa.Integer(), primary_key=True),
        sa.Column("tender_id",        sa.Integer(), sa.ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("risk_score",       sa.Float(),   nullable=False),
        sa.Column("risk_category",    RISKCATEGORY, nullable=False),
        sa.Column("generated_at",     sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("model_version",    sa.String(50), nullable=False, server_default="stub-0.1"),
        sa.Column("explanation_json", sa.Text(),     nullable=True),
    )
    op.create_index("ix_risk_assessments_id",        "risk_assessments", ["id"],        unique=False)
    op.create_index("ix_risk_assessments_tender_id", "risk_assessments", ["tender_id"], unique=False)

    # ── audit_logs ────────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("id",            sa.Integer(),   primary_key=True),
        sa.Column("action",        sa.String(100), nullable=False),
        sa.Column("entity_type",   sa.String(100), nullable=False),
        sa.Column("entity_id",     sa.Integer(),   nullable=False),
        sa.Column("actor",         sa.String(200), nullable=True),
        sa.Column("detail",        sa.Text(),      nullable=True),
        sa.Column("timestamp",     sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("previous_hash", sa.String(64),  nullable=True),
        sa.Column("current_hash",  sa.String(64),  nullable=False),
    )
    op.create_index("ix_audit_logs_id",          "audit_logs", ["id"],          unique=False)
    op.create_index("ix_audit_logs_entity_type", "audit_logs", ["entity_type"], unique=False)
    op.create_index("ix_audit_logs_entity_id",   "audit_logs", ["entity_id"],   unique=False)
    op.create_index("ix_audit_logs_timestamp",   "audit_logs", ["timestamp"],   unique=False)

    # ── quarantine_records ────────────────────────────────────────────────
    op.create_table(
        "quarantine_records",
        sa.Column("id",            sa.Integer(),   primary_key=True),
        sa.Column("source_file",   sa.String(500), nullable=True),
        sa.Column("source_row",    sa.Integer(),   nullable=True),
        sa.Column("entity_type",   sa.String(50),  nullable=False),
        sa.Column("raw_data",      sa.Text(),      nullable=False),
        sa.Column("reason",        QUARANTINEREASON, nullable=False),
        sa.Column("reason_detail", sa.Text(),      nullable=True),
        sa.Column("status",        QUARANTINESTATUS, nullable=False, server_default="pending"),
        sa.Column("created_at",    sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at",   sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_quarantine_records_id",     "quarantine_records", ["id"],     unique=False)
    op.create_index("ix_quarantine_records_status", "quarantine_records", ["status"], unique=False)


def downgrade() -> None:
    op.drop_table("quarantine_records")
    op.drop_table("audit_logs")
    op.drop_table("risk_assessments")
    op.drop_table("vendor_relationships")
    op.drop_table("bids")
    op.drop_table("tenders")
    op.drop_table("vendors")

    conn = op.get_bind()
    for enum_name in (
        "quarantinestatus", "quarantinereason", "riskcategory",
        "relationshiptype", "tendercategory", "tenderstatus",
    ):
        conn.execute(sa.text(f"DROP TYPE IF EXISTS {enum_name}"))
