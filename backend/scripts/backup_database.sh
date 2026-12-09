#!/bin/bash
#
# TenderGuard AI Database Backup Script
#
# Features:
# - Full PostgreSQL backups with pg_dump
# - Compression (gzip)
# - Retention policy (30 days)
# - Off-site replication (optional)
# - Backup verification
# - Email notifications on failure
#
# Usage:
#   ./backup_database.sh [full|incremental]
#
# Cron Example (daily at 2 AM):
#   0 2 * * * /app/backend/scripts/backup_database.sh full >> /var/log/tenderguard/backup.log 2>&1

set -euo pipefail

# ============================================================================
# Configuration
# ============================================================================

BACKUP_TYPE="${1:-full}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_DIR="/var/backups/tenderguard/database"
LOG_DIR="/var/log/tenderguard"
LOG_FILE="${LOG_DIR}/backup.log"

# Database credentials (from environment or .env file)
DB_HOST="${DB_HOST:-db}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-tenderguard}"
DB_USER="${DB_USER:-tenderguard}"
DB_PASSWORD="${DB_PASSWORD:-tenderguard}"

# Retention policy
RETENTION_DAYS=30
RETENTION_WEEKLY=12  # Keep 12 weekly backups (3 months)
RETENTION_MONTHLY=12  # Keep 12 monthly backups (1 year)

# Off-site backup (optional)
OFFSITE_ENABLED="${OFFSITE_BACKUP_ENABLED:-false}"
OFFSITE_PATH="${OFFSITE_BACKUP_PATH:-/mnt/offsite_backup}"

# Notification
EMAIL_ENABLED="${BACKUP_EMAIL_ENABLED:-false}"
EMAIL_TO="${BACKUP_EMAIL_TO:-admin@tenderguard.ai}"

# ============================================================================
# Functions
# ============================================================================

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "${LOG_FILE}"
}

error() {
    log "ERROR: $*"
    send_notification "FAILED" "$*"
    exit 1
}

send_notification() {
    local status="$1"
    local message="$2"
    
    if [ "${EMAIL_ENABLED}" = "true" ]; then
        echo "Backup ${status}: ${message}" | \
            mail -s "TenderGuard Backup ${status}" "${EMAIL_TO}" || true
    fi
}

check_prerequisites() {
    log "Checking prerequisites..."
    
    # Check pg_dump
    if ! command -v pg_dump &> /dev/null; then
        error "pg_dump not found. Install postgresql-client."
    fi
    
    # Check gzip
    if ! command -v gzip &> /dev/null; then
        error "gzip not found."
    fi
    
    # Create backup directory
    mkdir -p "${BACKUP_DIR}"
    mkdir -p "${LOG_DIR}"
    
    # Check database connectivity
    if ! PGPASSWORD="${DB_PASSWORD}" psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d "${DB_NAME}" -c "SELECT 1" &> /dev/null; then
        error "Cannot connect to database"
    fi
    
    log "Prerequisites OK"
}

perform_full_backup() {
    local backup_file="${BACKUP_DIR}/full_${TIMESTAMP}.sql.gz"
    
    log "Starting full backup..."
    log "  Database: ${DB_NAME}@${DB_HOST}:${DB_PORT}"
    log "  Backup file: ${backup_file}"
    
    # Perform backup with compression
    if PGPASSWORD="${DB_PASSWORD}" pg_dump \
        -h "${DB_HOST}" \
        -p "${DB_PORT}" \
        -U "${DB_USER}" \
        -d "${DB_NAME}" \
        --format=plain \
        --clean \
        --create \
        --if-exists \
        | gzip > "${backup_file}"; then
        
        local size=$(du -h "${backup_file}" | cut -f1)
        log "✓ Full backup completed: ${size}"
        
        # Verify backup integrity
        verify_backup "${backup_file}"
        
        # Tag as weekly/monthly if applicable
        tag_periodic_backups "${backup_file}"
        
        # Replicate off-site
        if [ "${OFFSITE_ENABLED}" = "true" ]; then
            replicate_offsite "${backup_file}"
        fi
        
        return 0
    else
        error "Full backup failed"
    fi
}

perform_incremental_backup() {
    # PostgreSQL doesn't have native incremental backups
    # This would require WAL archiving or pg_basebackup with WAL
    # For now, perform full backup
    log "Note: PostgreSQL incremental backups require WAL archiving"
    log "Performing full backup instead..."
    perform_full_backup
}

verify_backup() {
    local backup_file="$1"
    
    log "Verifying backup integrity..."
    
    # Check gzip integrity
    if gzip -t "${backup_file}" 2>/dev/null; then
        log "✓ Backup file integrity verified"
    else
        error "Backup file is corrupted!"
    fi
    
    # Check file size (should be > 1KB)
    local size=$(stat -f%z "${backup_file}" 2>/dev/null || stat -c%s "${backup_file}")
    if [ "${size}" -lt 1024 ]; then
        error "Backup file is suspiciously small (${size} bytes)"
    fi
    
    log "✓ Backup verification passed"
}

tag_periodic_backups() {
    local backup_file="$1"
    local day_of_week=$(date +%u)  # 1-7 (Monday-Sunday)
    local day_of_month=$(date +%d)
    
    # Weekly backup (Sunday)
    if [ "${day_of_week}" -eq 7 ]; then
        local weekly_link="${BACKUP_DIR}/weekly_$(date +%Y%m%d).sql.gz"
        cp "${backup_file}" "${weekly_link}"
        log "Tagged as weekly backup: ${weekly_link}"
    fi
    
    # Monthly backup (1st of month)
    if [ "${day_of_month}" -eq "01" ]; then
        local monthly_link="${BACKUP_DIR}/monthly_$(date +%Y%m).sql.gz"
        cp "${backup_file}" "${monthly_link}"
        log "Tagged as monthly backup: ${monthly_link}"
    fi
}

replicate_offsite() {
    local backup_file="$1"
    
    log "Replicating backup to off-site location..."
    
    if [ ! -d "${OFFSITE_PATH}" ]; then
        log "⚠ Off-site path not accessible: ${OFFSITE_PATH}"
        return 1
    fi
    
    if cp "${backup_file}" "${OFFSITE_PATH}/"; then
        log "✓ Off-site replication successful"
    else
        log "⚠ Off-site replication failed"
        return 1
    fi
}

cleanup_old_backups() {
    log "Cleaning up old backups (retention: ${RETENTION_DAYS} days)..."
    
    # Daily backups: keep for RETENTION_DAYS
    find "${BACKUP_DIR}" -name "full_*.sql.gz" -mtime +${RETENTION_DAYS} -delete
    
    # Weekly backups: keep for RETENTION_WEEKLY weeks
    local weekly_cutoff=$(date -d "-${RETENTION_WEEKLY} weeks" +%Y%m%d 2>/dev/null || date -v-${RETENTION_WEEKLY}w +%Y%m%d)
    find "${BACKUP_DIR}" -name "weekly_*.sql.gz" | while read -r file; do
        file_date=$(echo "$file" | grep -oP 'weekly_\K\d{8}' || echo "$file" | grep -oE 'weekly_[0-9]{8}' | cut -d_ -f2)
        if [ "${file_date}" -lt "${weekly_cutoff}" ]; then
            rm -f "$file"
            log "Removed old weekly backup: $(basename $file)"
        fi
    done
    
    # Monthly backups: keep for RETENTION_MONTHLY months
    local monthly_cutoff=$(date -d "-${RETENTION_MONTHLY} months" +%Y%m 2>/dev/null || date -v-${RETENTION_MONTHLY}m +%Y%m)
    find "${BACKUP_DIR}" -name "monthly_*.sql.gz" | while read -r file; do
        file_month=$(echo "$file" | grep -oP 'monthly_\K\d{6}' || echo "$file" | grep -oE 'monthly_[0-9]{6}' | cut -d_ -f2)
        if [ "${file_month}" -lt "${monthly_cutoff}" ]; then
            rm -f "$file"
            log "Removed old monthly backup: $(basename $file)"
        fi
    done
    
    log "✓ Cleanup completed"
}

# ============================================================================
# Main
# ============================================================================

main() {
    log "========================================================================"
    log "TenderGuard AI Database Backup"
    log "========================================================================"
    log "Type: ${BACKUP_TYPE}"
    log "Timestamp: ${TIMESTAMP}"
    log ""
    
    # Check prerequisites
    check_prerequisites
    
    # Perform backup based on type
    case "${BACKUP_TYPE}" in
        full)
            perform_full_backup
            ;;
        incremental)
            perform_incremental_backup
            ;;
        *)
            error "Invalid backup type: ${BACKUP_TYPE}. Use 'full' or 'incremental'"
            ;;
    esac
    
    # Cleanup old backups
    cleanup_old_backups
    
    log ""
    log "========================================================================"
    log "Backup completed successfully"
    log "========================================================================"
    
    send_notification "SUCCESS" "Backup completed: ${TIMESTAMP}"
}

# Run main function
main "$@"
