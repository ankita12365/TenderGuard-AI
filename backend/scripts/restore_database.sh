#!/bin/bash
#
# TenderGuard AI Database Restore Script
#
# DANGER: This script will DROP and recreate the database!
# Only use for disaster recovery or testing.
#
# Usage:
#   ./restore_database.sh <backup_file>
#
# Example:
#   ./restore_database.sh /var/backups/tenderguard/database/full_20260831_020000.sql.gz

set -euo pipefail

# ============================================================================
# Configuration
# ============================================================================

BACKUP_FILE="${1:-}"
LOG_DIR="/var/log/tenderguard"
LOG_FILE="${LOG_DIR}/restore.log"

# Database credentials
DB_HOST="${DB_HOST:-db}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-tenderguard}"
DB_USER="${DB_USER:-tenderguard}"
DB_PASSWORD="${DB_PASSWORD:-tenderguard}"

# Safety checks
ALLOW_PRODUCTION_RESTORE="${ALLOW_PRODUCTION_RESTORE:-false}"
ENVIRONMENT="${ENVIRONMENT:-development}"

# ============================================================================
# Functions
# ============================================================================

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "${LOG_FILE}"
}

error() {
    log "ERROR: $*"
    exit 1
}

check_prerequisites() {
    log "Checking prerequisites..."
    
    # Check backup file
    if [ -z "${BACKUP_FILE}" ]; then
        error "Usage: $0 <backup_file>"
    fi
    
    if [ ! -f "${BACKUP_FILE}" ]; then
        error "Backup file not found: ${BACKUP_FILE}"
    fi
    
    # Check psql
    if ! command -v psql &> /dev/null; then
        error "psql not found. Install postgresql-client."
    fi
    
    # Check gunzip
    if ! command -v gunzip &> /dev/null; then
        error "gunzip not found."
    fi
    
    # Safety check: prevent accidental production restore
    if [ "${ENVIRONMENT}" = "production" ] && [ "${ALLOW_PRODUCTION_RESTORE}" != "true" ]; then
        error "Production restore blocked. Set ALLOW_PRODUCTION_RESTORE=true to override."
    fi
    
    # Create log directory
    mkdir -p "${LOG_DIR}"
    
    log "Prerequisites OK"
}

verify_backup_file() {
    log "Verifying backup file..."
    
    # Check gzip integrity
    if ! gzip -t "${BACKUP_FILE}" 2>/dev/null; then
        error "Backup file is corrupted or not a valid gzip file"
    fi
    
    # Check file size
    local size=$(stat -f%z "${BACKUP_FILE}" 2>/dev/null || stat -c%s "${BACKUP_FILE}")
    if [ "${size}" -lt 1024 ]; then
        error "Backup file is suspiciously small (${size} bytes)"
    fi
    
    log "✓ Backup file verified: $(du -h "${BACKUP_FILE}" | cut -f1)"
}

confirm_restore() {
    log ""
    log "========================================================================"
    log "WARNING: This will DROP and recreate the database!"
    log "========================================================================"
    log "Database: ${DB_NAME}@${DB_HOST}:${DB_PORT}"
    log "Backup:   ${BACKUP_FILE}"
    log "Environment: ${ENVIRONMENT}"
    log ""
    
    if [ "${ENVIRONMENT}" = "production" ]; then
        log "⚠️  PRODUCTION ENVIRONMENT ⚠️"
        log ""
    fi
    
    read -p "Are you sure you want to continue? (yes/no): " confirm
    
    if [ "${confirm}" != "yes" ]; then
        log "Restore cancelled by user"
        exit 0
    fi
    
    log "Proceeding with restore..."
}

perform_restore() {
    log "Starting database restore..."
    
    # Decompress and restore
    if gunzip -c "${BACKUP_FILE}" | \
        PGPASSWORD="${DB_PASSWORD}" psql \
        -h "${DB_HOST}" \
        -p "${DB_PORT}" \
        -U "${DB_USER}" \
        -d postgres \
        --set ON_ERROR_STOP=on; then
        
        log "✓ Database restored successfully"
        return 0
    else
        error "Database restore failed"
    fi
}

verify_restore() {
    log "Verifying restored database..."
    
    # Check database exists
    if ! PGPASSWORD="${DB_PASSWORD}" psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d "${DB_NAME}" -c "SELECT 1" &> /dev/null; then
        error "Restored database is not accessible"
    fi
    
    # Check table count
    local table_count=$(PGPASSWORD="${DB_PASSWORD}" psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d "${DB_NAME}" -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public'" | tr -d ' ')
    
    if [ "${table_count}" -lt 5 ]; then
        log "⚠ Warning: Only ${table_count} tables found (expected more)"
    else
        log "✓ Found ${table_count} tables"
    fi
    
    # Check record counts
    log "Sample record counts:"
    PGPASSWORD="${DB_PASSWORD}" psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d "${DB_NAME}" -c "
        SELECT 'tenders' as table, COUNT(*) as count FROM tenders
        UNION ALL SELECT 'vendors', COUNT(*) FROM vendors
        UNION ALL SELECT 'bids', COUNT(*) FROM bids
        UNION ALL SELECT 'audit_logs', COUNT(*) FROM audit_logs;
    " || log "⚠ Could not query table counts"
    
    log "✓ Restore verification completed"
}

# ============================================================================
# Main
# ============================================================================

main() {
    log "========================================================================"
    log "TenderGuard AI Database Restore"
    log "========================================================================"
    log ""
    
    # Check prerequisites
    check_prerequisites
    
    # Verify backup file
    verify_backup_file
    
    # Confirm with user
    confirm_restore
    
    # Perform restore
    perform_restore
    
    # Verify restore
    verify_restore
    
    log ""
    log "========================================================================"
    log "Restore completed successfully"
    log "========================================================================"
    log ""
    log "IMPORTANT: Run database migrations if schema has changed:"
    log "  cd /app/backend && alembic upgrade head"
}

# Run main function
main "$@"
