"""Add MVP tables and columns: Vendor KYC & Vault, Sealed Bids, Tender Corrigenda, Clarifications, and Bid Evaluations

Revision ID: 0006
Revises: 0005
Create Date: 2026-09-04
"""
from __future__ import annotations
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── 1. Vendors KYC columns ────────────────────────────────────────────────
    op.add_column("vendors", sa.Column("gstin", sa.String(15), nullable=True))
    op.add_column("vendors", sa.Column("pan", sa.String(10), nullable=True))
    op.add_column("vendors", sa.Column("kyc_status", sa.String(30), nullable=False, server_default="PENDING_VERIFICATION"))
    op.add_column("vendors", sa.Column("kyc_notes", sa.Text(), nullable=True))
    op.add_column("vendors", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("vendors", sa.Column("verified_by", sa.String(200), nullable=True))
    op.add_column("vendors", sa.Column("is_blacklisted", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("vendors", sa.Column("blacklist_reason", sa.Text(), nullable=True))
    op.create_index("ix_vendors_gstin", "vendors", ["gstin"], unique=False)
    op.create_index("ix_vendors_pan", "vendors", ["pan"], unique=False)
    op.create_index("ix_vendors_kyc_status", "vendors", ["kyc_status"], unique=False)

    # ── 2. Vendor Documents Vault table ───────────────────────────────────────
    op.create_table(
        "vendor_documents",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("vendor_id", sa.Integer(), sa.ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("doc_type", sa.String(50), nullable=False),
        sa.Column("doc_name", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("mime_type", sa.String(100), nullable=True, server_default="application/pdf"),
        sa.Column("is_encrypted", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── 3. Tenders drafting, corrigenda & award columns ───────────────────────
    op.add_column("tenders", sa.Column("corrigendum_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("tenders", sa.Column("is_financial_opened", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("tenders", sa.Column("financial_opened_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenders", sa.Column("financial_opened_by", sa.String(200), nullable=True))
    op.add_column("tenders", sa.Column("emd_required_amount", sa.Float(), nullable=True, server_default="0.0"))
    op.add_column("tenders", sa.Column("evaluation_criteria", sa.Text(), nullable=True))
    op.add_column("tenders", sa.Column("awarded_vendor_id", sa.Integer(), sa.ForeignKey("vendors.id", ondelete="SET NULL"), nullable=True))
    op.add_column("tenders", sa.Column("award_date", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenders", sa.Column("contract_document_url", sa.String(500), nullable=True))
    op.add_column("tenders", sa.Column("contract_signed", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("tenders", sa.Column("contract_signed_at", sa.DateTime(timezone=True), nullable=True))

    # ── 4. Tender Corrigenda table ────────────────────────────────────────────
    op.create_table(
        "tender_corrigenda",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("tender_id", sa.Integer(), sa.ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("corrigendum_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("new_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("new_estimated_value", sa.Float(), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("issued_by", sa.String(200), nullable=True),
    )

    # ── 5. Tender Clarifications (Q&A) table ──────────────────────────────────
    op.create_table(
        "tender_clarifications",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("tender_id", sa.Integer(), sa.ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("vendor_id", sa.Integer(), sa.ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("asked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("answered_by", sa.String(200), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default="true"),
    )

    # ── 6. Bids sealed envelope, EMD, and E-sign columns ─────────────────────
    op.add_column("bids", sa.Column("technical_proposal", sa.Text(), nullable=True))
    op.add_column("bids", sa.Column("financial_encrypted_payload", sa.Text(), nullable=True))
    op.add_column("bids", sa.Column("financial_hash", sa.String(64), nullable=True))
    op.add_column("bids", sa.Column("is_financial_opened", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("bids", sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("bids", sa.Column("opened_by", sa.String(200), nullable=True))
    op.add_column("bids", sa.Column("emd_paid", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("bids", sa.Column("emd_amount", sa.Float(), nullable=True))
    op.add_column("bids", sa.Column("emd_payment_ref", sa.String(100), nullable=True))
    op.add_column("bids", sa.Column("emd_status", sa.String(30), nullable=True, server_default="PENDING"))
    op.add_column("bids", sa.Column("signature_hash", sa.String(128), nullable=True))
    op.add_column("bids", sa.Column("signed_by_name", sa.String(200), nullable=True))
    op.add_column("bids", sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("bids", sa.Column("status", sa.String(30), nullable=True, server_default="SUBMITTED"))

    # ── 7. Bid Evaluations table ─────────────────────────────────────────────
    op.create_table(
        "bid_evaluations",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("bid_id", sa.Integer(), sa.ForeignKey("bids.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("evaluator_name", sa.String(200), nullable=False),
        sa.Column("technical_score", sa.Float(), nullable=False),
        sa.Column("criteria_scores", sa.Text(), nullable=True),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("bid_evaluations")
    op.drop_table("tender_clarifications")
    op.drop_table("tender_corrigenda")
    op.drop_table("vendor_documents")
    # Drop added columns
    for col in ["contract_signed_at", "contract_signed", "contract_document_url", "award_date",
                "awarded_vendor_id", "evaluation_criteria", "emd_required_amount",
                "financial_opened_by", "financial_opened_at", "is_financial_opened", "corrigendum_version"]:
        op.drop_column("tenders", col)
    for col in ["status", "signed_at", "signed_by_name", "signature_hash", "emd_status",
                "emd_payment_ref", "emd_amount", "emd_paid", "opened_by", "opened_at",
                "is_financial_opened", "financial_hash", "financial_encrypted_payload", "technical_proposal"]:
        op.drop_column("bids", col)
    for col in ["blacklist_reason", "is_blacklisted", "verified_by", "verified_at",
                "kyc_notes", "kyc_status", "pan", "gstin"]:
        op.drop_column("vendors", col)
