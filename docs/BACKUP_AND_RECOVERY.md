# Backup and Recovery Procedures

## Overview

Comprehensive backup and recovery strategy for TenderGuard AI database with automated backups, retention policies, off-site replication, and disaster recovery procedures.

---

## Backup Strategy

### Backup Types

| Type | Frequency | Retention | Purpose |
|------|-----------|-----------|---------|
| **Full Daily** | Daily at 2 AM | 30 days | Daily recovery point |
| **Weekly** | Sunday at 2 AM | 12 weeks (3 months) | Medium-term recovery |
| **Monthly** | 1st of month at 2 AM | 12 months (1 year) | Long-term recovery |
| **Off-site** | Daily after backup | Same as source | Disaster recovery |

### Storage Locations

- **Primary:** `/var/backups/tenderguard/database/`
- **Off-site:** `/mnt/offsite_backup/` (NAS/cloud storage)
- **Archive:** Cold storage for monthly backups (optional)

---

## Automated Backup Setup

### 1. Configure Cron Job

```bash
# Edit crontab
crontab -e

# Add backup schedule
# Daily full backup at 2 AM
0 2 * * * /app/backend/scripts/backup_database.sh full >> /var/log/tenderguard/backup_cron.log 2>&1
```

### 2. Environment Variables

Create `/etc/tenderguard/backup.env`:

```bash
# Database connection
DB_HOST=db
DB_PORT=5432
DB_NAME=tenderguard
DB_USER=tenderguard
DB_PASSWORD=your_secure_password

# Backup configuration
BACKUP_DIR=/var/backups/tenderguard/database
RETENTION_DAYS=30

# Off-site replication
OFFSITE_BACKUP_ENABLED=true
OFFSITE_BACKUP_PATH=/mnt/offsite_backup

# Email notifications
BACKUP_EMAIL_ENABLED=true
BACKUP_EMAIL_TO=admin@tenderguard.ai
```

### 3. Create Required Directories

```bash
sudo mkdir -p /var/backups/tenderguard/database
sudo mkdir -p /var/log/tenderguard
sudo chown tenderguard:tenderguard /var/backups/tenderguard/database
sudo chown tenderguard:tenderguard /var/log/tenderguard
```

---

## Manual Backup

### Full Backup

```bash
cd /app/backend
./scripts/backup_database.sh full
```

### Output

```
========================================================================
TenderGuard AI Database Backup
========================================================================
Type: full
Timestamp: 20260831_020000

[2026-08-31 02:00:00] Checking prerequisites...
[2026-08-31 02:00:00] Prerequisites OK
[2026-08-31 02:00:01] Starting full backup...
[2026-08-31 02:00:01]   Database: tenderguard@db:5432
[2026-08-31 02:00:01]   Backup file: /var/backups/tenderguard/database/full_20260831_020000.sql.gz
[2026-08-31 02:03:45] ✓ Full backup completed: 142M
[2026-08-31 02:03:45] Verifying backup integrity...
[2026-08-31 02:03:46] ✓ Backup file integrity verified
[2026-08-31 02:03:46] ✓ Backup verification passed
[2026-08-31 02:03:47] Replicating backup to off-site location...
[2026-08-31 02:04:12] ✓ Off-site replication successful
[2026-08-31 02:04:13] Cleaning up old backups (retention: 30 days)...
[2026-08-31 02:04:14] ✓ Cleanup completed

========================================================================
Backup completed successfully
========================================================================
```

---

## Disaster Recovery

### Scenario 1: Database Corruption

**Symptoms:** Application errors, data inconsistencies, failed queries

**Recovery Steps:**

1. **Stop application**
   ```bash
   docker-compose stop backend
   ```

2. **Identify last good backup**
   ```bash
   ls -lh /var/backups/tenderguard/database/
   ```

3. **Restore from backup**
   ```bash
   cd /app/backend
   ./scripts/restore_database.sh /var/backups/tenderguard/database/full_20260830_020000.sql.gz
   ```

4. **Run migrations (if needed)**
   ```bash
   cd /app/backend
   alembic upgrade head
   ```

5. **Verify data integrity**
   ```bash
   psql -h db -U tenderguard -d tenderguard -c "SELECT COUNT(*) FROM tenders;"
   ```

6. **Restart application**
   ```bash
   docker-compose start backend
   ```

**Expected Downtime:** 10-30 minutes

---

### Scenario 2: Ransomware Attack

**Symptoms:** Files encrypted, ransom note, inaccessible data

**Recovery Steps:**

1. **Isolate infected systems**
   ```bash
   # Disconnect from network
   docker-compose down
   # Disable network interfaces
   ```

2. **Assess damage**
   - Check if backups are encrypted
   - Verify off-site backups are intact
   - Document extent of infection

3. **Clean environment**
   - Wipe infected systems
   - Reinstall OS and Docker
   - Deploy fresh TenderGuard AI containers

4. **Restore from off-site backup**
   ```bash
   # Copy backup from off-site
   rsync -avz /mnt/offsite_backup/full_20260830_020000.sql.gz /var/backups/

   # Restore
   ./scripts/restore_database.sh /var/backups/full_20260830_020000.sql.gz
   ```

5. **Verify restoration**
   - Run authorization tests
   - Check audit logs
   - Verify data integrity

6. **Strengthen security**
   - Change all passwords
   - Review access logs
   - Implement additional hardening

**Expected Downtime:** 2-6 hours

---

### Scenario 3: Accidental Data Deletion

**Symptoms:** Missing records, user reports data loss

**Recovery Steps:**

1. **Stop application immediately**
   ```bash
   docker-compose stop backend
   ```

2. **Create snapshot of current state** (for forensics)
   ```bash
   ./scripts/backup_database.sh full
   mv /var/backups/tenderguard/database/full_*.sql.gz /var/backups/tenderguard/database/forensic_snapshot.sql.gz
   ```

3. **Determine deletion timeframe**
   - Check audit logs
   - Interview user who reported issue
   - Identify last known good state

4. **Restore to point before deletion**
   ```bash
   ./scripts/restore_database.sh /var/backups/tenderguard/database/full_20260830_020000.sql.gz
   ```

5. **Merge recent data if needed**
   - Export new data from forensic snapshot
   - Import into restored database
   - Verify no duplicates

6. **Restart and verify**
   ```bash
   docker-compose start backend
   # Test affected functionality
   ```

**Expected Downtime:** 30-90 minutes

---

## Restoration Procedures

### Production Restore (High Risk)

**DANGER:** This will overwrite production database!

```bash
# Set environment variables
export ENVIRONMENT=production
export ALLOW_PRODUCTION_RESTORE=true
export DB_PASSWORD=production_password

# Restore with confirmation
cd /app/backend
./scripts/restore_database.sh /var/backups/tenderguard/database/full_20260830_020000.sql.gz
```

**Safety Checks:**
- Requires explicit `ALLOW_PRODUCTION_RESTORE=true`
- Interactive confirmation prompt
- Logs all actions to `/var/log/tenderguard/restore.log`

---

### Staging/Development Restore

```bash
# No safety prompts needed
cd /app/backend
./scripts/restore_database.sh /var/backups/tenderguard/database/full_20260830_020000.sql.gz
```

---

## Testing Recovery Procedures

### Monthly Recovery Test

**Purpose:** Verify backups are restorable and RTO/RPO targets are met

**Procedure:**

1. **Select random backup**
   ```bash
   BACKUP_FILE=$(ls /var/backups/tenderguard/database/full_*.sql.gz | shuf -n 1)
   echo "Testing: $BACKUP_FILE"
   ```

2. **Restore to test environment**
   ```bash
   export DB_NAME=tenderguard_test
   ./scripts/restore_database.sh "$BACKUP_FILE"
   ```

3. **Verify data integrity**
   ```bash
   psql -h db -U tenderguard -d tenderguard_test -f tests/verify_data.sql
   ```

4. **Document results**
   - Restore time (RTO)
   - Data completeness (RPO)
   - Any issues encountered

5. **Clean up**
   ```bash
   psql -h db -U tenderguard -c "DROP DATABASE tenderguard_test;"
   ```

**Run Schedule:** 1st of each month

---

## Monitoring and Alerts

### Backup Success Monitoring

```bash
# Check last backup status
tail -20 /var/log/tenderguard/backup.log

# Expected output
[2026-08-31 02:04:14] ✓ Cleanup completed
[2026-08-31 02:04:14] ========================================================================
[2026-08-31 02:04:14] Backup completed successfully
[2026-08-31 02:04:14] ========================================================================
```

### Automated Monitoring Script

Create `/app/backend/scripts/check_backup_health.sh`:

```bash
#!/bin/bash

BACKUP_DIR="/var/backups/tenderguard/database"
LATEST_BACKUP=$(ls -t ${BACKUP_DIR}/full_*.sql.gz | head -1)
BACKUP_AGE_HOURS=$(( ($(date +%s) - $(stat -c %Y "$LATEST_BACKUP")) / 3600 ))

if [ "$BACKUP_AGE_HOURS" -gt 26 ]; then
    echo "CRITICAL: Latest backup is ${BACKUP_AGE_HOURS} hours old!"
    # Send alert
    exit 2
elif [ "$BACKUP_AGE_HOURS" -gt 24 ]; then
    echo "WARNING: Latest backup is ${BACKUP_AGE_HOURS} hours old"
    exit 1
else
    echo "OK: Latest backup is ${BACKUP_AGE_HOURS} hours old"
    exit 0
fi
```

Add to cron:
```bash
# Check backup health every 6 hours
0 */6 * * * /app/backend/scripts/check_backup_health.sh || mail -s "TenderGuard Backup Alert" admin@tenderguard.ai
```

---

## Docker Compose Integration

### docker-compose.yml

```yaml
services:
  backup:
    image: tenderguard-backend
    command: /app/scripts/backup_database.sh full
    volumes:
      - backup_data:/var/backups/tenderguard/database
      - backup_logs:/var/log/tenderguard
      - offsite_backup:/mnt/offsite_backup
    environment:
      - DB_HOST=db
      - DB_NAME=tenderguard
      - DB_USER=tenderguard
      - DB_PASSWORD=${DB_PASSWORD}
      - OFFSITE_BACKUP_ENABLED=true
      - BACKUP_EMAIL_ENABLED=true
    networks:
      - tenderguard_network
    restart: "no"  # Don't auto-restart; run via cron

volumes:
  backup_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /var/backups/tenderguard/database
  
  offsite_backup:
    driver: local
    driver_opts:
      type: nfs
      o: addr=nas.internal,rw
      device: ":/backups/tenderguard"
```

---

## Recovery Time/Point Objectives

| Scenario | RTO (Recovery Time) | RPO (Recovery Point) |
|----------|---------------------|----------------------|
| Database corruption | 15 minutes | Last backup (max 24h) |
| Hardware failure | 30 minutes | Last backup (max 24h) |
| Ransomware | 4 hours | Last off-site backup (max 24h) |
| Accidental deletion | 30 minutes | Last backup (max 24h) |
| Data center disaster | 8 hours | Last off-site backup (max 24h) |

---

## Compliance Requirements

### SOC 2

- ✓ Automated daily backups
- ✓ Off-site replication
- ✓ Backup verification
- ✓ Documented recovery procedures
- ✓ Monthly recovery testing

### ISO 27001

- ✓ A.12.3.1: Backup procedures
- ✓ A.17.1.3: Verify backup arrangements
- ✓ A.17.2.1: Availability of information processing

### GDPR

- ✓ Data resilience (Article 32)
- ✓ Backup encryption (at rest)
- ✓ Access controls

---

## Troubleshooting

### Backup Fails with "Permission Denied"

**Solution:**
```bash
sudo chown -R tenderguard:tenderguard /var/backups/tenderguard
sudo chmod 700 /var/backups/tenderguard/database
```

---

### Restore Fails with "Database already exists"

**Solution:**
```bash
# Drop existing database first
psql -h db -U postgres -c "DROP DATABASE tenderguard;"
# Then retry restore
```

---

### Off-site Replication Fails

**Solution:**
```bash
# Check mount
mount | grep offsite_backup

# Test write permissions
touch /mnt/offsite_backup/test.txt

# Check NFS connectivity
showmount -e nas.internal
```

---

**Document Version:** 1.0  
**Last Updated:** August 31, 2026  
**Security Classification:** Internal Use
