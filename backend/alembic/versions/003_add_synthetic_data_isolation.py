"""Add synthetic data isolation flags

Revision ID: 003
Revises: 002
Create Date: 2026-08-31

SECURITY: Isolate synthetic/demo data from operational production data.
Adds is_synthetic boolean flag to key tables to prevent demo data pollution.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Add is_synthetic column to tables that may contain demo/test data.
    
    Strategy:
    1. Add column with default=False (operational data)
    2. Mark existing records as operational (is_synthetic=False)
    3. Future demo seeding functions will explicitly set is_synthetic=True
    4. Production queries will filter WHERE is_synthetic = False
    """
    
    # Core operational tables
    op.add_column('tenders', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('vendors', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('bids', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('boq_items', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('vendor_relationships', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    
    # Analysis and tracking tables
    op.add_column('risk_assessments', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('quarantine_records', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('activity_logs', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('audit_logs', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('ingest_jobs', sa.Column('is_synthetic', sa.Boolean(), nullable=False, server_default='false'))
    
    # Create indexes for efficient filtering
    op.create_index('idx_tenders_is_synthetic', 'tenders', ['is_synthetic'])
    op.create_index('idx_vendors_is_synthetic', 'vendors', ['is_synthetic'])
    op.create_index('idx_bids_is_synthetic', 'bids', ['is_synthetic'])
    op.create_index('idx_audit_logs_is_synthetic', 'audit_logs', ['is_synthetic'])
    
    # Note: User and UserSession tables intentionally excluded
    # - Users are real accounts (never synthetic)
    # - UserSessions track real authentication events


def downgrade() -> None:
    """Remove synthetic data isolation."""
    
    # Drop indexes
    op.drop_index('idx_audit_logs_is_synthetic', table_name='audit_logs')
    op.drop_index('idx_bids_is_synthetic', table_name='bids')
    op.drop_index('idx_vendors_is_synthetic', table_name='vendors')
    op.drop_index('idx_tenders_is_synthetic', table_name='tenders')
    
    # Drop columns
    op.drop_column('ingest_jobs', 'is_synthetic')
    op.drop_column('audit_logs', 'is_synthetic')
    op.drop_column('activity_logs', 'is_synthetic')
    op.drop_column('quarantine_records', 'is_synthetic')
    op.drop_column('risk_assessments', 'is_synthetic')
    op.drop_column('vendor_relationships', 'is_synthetic')
    op.drop_column('boq_items', 'is_synthetic')
    op.drop_column('bids', 'is_synthetic')
    op.drop_column('vendors', 'is_synthetic')
    op.drop_column('tenders', 'is_synthetic')
