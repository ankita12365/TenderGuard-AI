# External Audit Checkpoint System

## Problem Statement

**SHA-256 hash chains in databases are tamper-evident but not immutable.**

Someone with sufficient database access could:
1. Modify audit records
2. Recompute the hash chain from that point forward
3. Leave no trace of tampering within the database itself

## Solution: External Checkpoints

Periodically export cryptographically signed snapshots of the audit chain to **external storage outside the database**. These checkpoints serve as immutable reference points that cannot be retroactively modified.

---

## Architecture

### Checkpoint Components

1. **Checkpoint Data** - Snapshot of audit chain state:
   - Total block count
   - Genesis block hash
   - Latest block hash
   - Sample of recent blocks (last 10)
   - Verification results
   - Timestamp and reason

2. **Cryptographic Signature** - HMAC-SHA256:
   - Signs entire checkpoint data
   - Uses JWT_SECRET_KEY (in production: HSM or key vault)
   - Prevents tampering with checkpoint files

3. **External Storage** - Filesystem outside database:
   - Default: `/var/tenderguard/audit_checkpoints`
   - Separate volume/filesystem from database
   - Read-only permissions after creation (chmod 444)
   - Append-only semantics

---

## Security Guarantees

✅ **Tamper Detection** - Comparing current chain to checkpoint reveals:
- Modified block hashes
- Deleted blocks
- Recomputed chain segments

✅ **Immutability** - Once written, checkpoint files cannot be modified without breaking signature

✅ **External Verification** - Checkpoints can be verified by external auditors without database access

✅ **Forensic Evidence** - Provides proof of audit state at specific points in time

---

## Usage

### Creating Checkpoints

#### Via API (Administrators Only)

```bash
# Create manual checkpoint
curl -X POST https://api.tenderguard.ai/api/v1/audit/checkpoint/export \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -d '{"reason": "manual"}'

# Response
{
  "checkpoint_file": "/var/tenderguard/audit_checkpoints/audit_checkpoint_20260831_120000_manual.json",
  "checkpoint_id": "20260831_120000_manual",
  "total_blocks": 15234,
  "chain_head_hash": "a3f5e8d9...",
  "signature": "8c2a4f1e...",
  "timestamp": "2026-08-31T12:00:00Z",
  "file_size_bytes": 12456
}
```

#### Via CLI

```bash
# Create checkpoint
cd /app/backend
python -m app.services.audit_checkpoint manual admin_name

# Verify checkpoint
python -m app.services.audit_checkpoint verify /var/tenderguard/audit_checkpoints/audit_checkpoint_*.json

# Compare to current state
python -m app.services.audit_checkpoint compare /var/tenderguard/audit_checkpoints/audit_checkpoint_*.json

# List all checkpoints
python -m app.services.audit_checkpoint list
```

#### Scheduled (Cron)

```bash
# Run daily at midnight
0 0 * * * cd /app/backend && python scripts/scheduled_audit_checkpoint.py
```

Add to crontab:
```bash
crontab -e
# Add line:
0 0 * * * cd /app/backend && python scripts/scheduled_audit_checkpoint.py >> /var/log/tenderguard/checkpoint_cron.log 2>&1
```

---

### Verifying Checkpoints

#### Check Signature Integrity

```bash
curl https://api.tenderguard.ai/api/v1/audit/checkpoint/verify \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"checkpoint_file": "/var/tenderguard/audit_checkpoints/audit_checkpoint_20260831_120000_manual.json"}'

# Response
{
  "valid": true,
  "signature_valid": true,
  "checkpoint_id": "20260831_120000_manual",
  "timestamp": "2026-08-31T12:00:00Z",
  "total_blocks": 15234,
  "chain_head_hash": "a3f5e8d9...",
  "environment": "production"
}
```

#### Compare to Current State

```bash
curl https://api.tenderguard.ai/api/v1/audit/checkpoint/compare \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"checkpoint_file": "/var/tenderguard/audit_checkpoints/audit_checkpoint_20260831_120000_manual.json"}'

# Response (no tampering)
{
  "comparison_valid": true,
  "checkpoint_timestamp": "2026-08-31T12:00:00Z",
  "checkpoint_total_blocks": 15234,
  "current_total_blocks": 15847,
  "blocks_added_since_checkpoint": 613,
  "discrepancies": [],
  "discrepancy_count": 0
}

# Response (tampering detected)
{
  "comparison_valid": false,
  "discrepancies": [
    {
      "type": "hash_mismatch",
      "block_id": 1523,
      "checkpoint_hash": "a3f5e8d9...",
      "current_hash": "7b4c2e1a...",
      "detail": "Block hash does not match checkpoint"
    }
  ],
  "discrepancy_count": 1
}
```

---

## Checkpoint File Format

### Structure

```json
{
  "checkpoint": {
    "checkpoint_version": "1.0",
    "timestamp": "2026-08-31T12:00:00Z",
    "reason": "scheduled",
    "actor": "cron_job",
    "environment": "production",
    "chain_statistics": {
      "total_blocks": 15234,
      "genesis_block_id": 1,
      "genesis_hash": "0000000000000000000000000000000000000000000000000000000000000000",
      "latest_block_id": 15234,
      "latest_block_hash": "a3f5e8d9c4b2f1e0d8c7b6a5948372615049382716058493827160594837261",
      "chain_valid": true,
      "verification_timestamp": "2026-08-31T12:00:00.123456Z"
    },
    "block_sample": [
      {
        "id": 15225,
        "action": "BID_SEALED",
        "entity_type": "bid",
        "entity_id": 5042,
        "actor": "vendor_xyz",
        "detail": "Encrypted envelope submitted",
        "timestamp": "2026-08-31T11:45:23Z",
        "previous_hash": "f2e1d0c9b8a7968574635241302918...",
        "current_hash": "9f8e7d6c5b4a39281706958473625140..."
      }
      // ... 9 more recent blocks
    ]
  },
  "signature": "8c2a4f1e3d5b7a9f0e2c4d6b8a1c3e5f7d9b1a3c5e7f9d1b3a5c7e9f1d3b5a7c",
  "signing_algorithm": "HMAC-SHA256",
  "signature_verified": true
}
```

### File Permissions

```bash
-r--r--r-- 1 tenderguard tenderguard 12456 Aug 31 12:00 audit_checkpoint_20260831_120000_scheduled.json
```

Read-only (444) prevents accidental modification.

---

## Deployment

### Docker Compose

```yaml
services:
  backend:
    image: tenderguard-backend
    volumes:
      - audit_checkpoints:/var/tenderguard/audit_checkpoints
    environment:
      - CHECKPOINT_DIR=/var/tenderguard/audit_checkpoints

  checkpoint-job:
    image: tenderguard-backend
    command: python scripts/scheduled_audit_checkpoint.py
    volumes:
      - audit_checkpoints:/var/tenderguard/audit_checkpoints
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - CHECKPOINT_DIR=/var/tenderguard/audit_checkpoints

volumes:
  audit_checkpoints:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /mnt/checkpoint_volume  # Separate filesystem
```

### Kubernetes

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: audit-checkpoints
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
---
apiVersion: batch/v1
kind: CronJob
metadata:
  name: audit-checkpoint
spec:
  schedule: "0 0 * * *"  # Daily at midnight
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: checkpoint
            image: tenderguard-backend
            command: ["python", "scripts/scheduled_audit_checkpoint.py"]
            volumeMounts:
            - name: checkpoints
              mountPath: /var/tenderguard/audit_checkpoints
          volumes:
          - name: checkpoints
            persistentVolumeClaim:
              claimName: audit-checkpoints
          restartPolicy: OnFailure
```

---

## Best Practices

### 1. Checkpoint Frequency

| Environment | Frequency | Retention |
|-------------|-----------|-----------|
| Production | Daily | 365 days (1 year) |
| Staging | Weekly | 90 days |
| Development | On-demand | 30 days |

### 2. Storage Location

✅ **DO:**
- Store on separate filesystem/volume from database
- Use network-attached storage (NAS) or object storage (S3)
- Implement off-site backup replication
- Use append-only or WORM (Write-Once-Read-Many) storage

❌ **DON'T:**
- Store on same disk as database
- Store in database (defeats purpose)
- Allow write access after creation
- Delete old checkpoints without retention policy

### 3. Key Management

✅ **Production:**
- Use Hardware Security Module (HSM)
- Or cloud key management (AWS KMS, Azure Key Vault, GCP KMS)
- Rotate signing keys annually
- Store keys separate from checkpoints

❌ **Development:**
- Current implementation uses JWT_SECRET_KEY
- Acceptable for dev/test only
- **NEVER use in production without HSM/KMS**

### 4. Verification Schedule

- **Daily:** Automated verification of latest checkpoint
- **Weekly:** Spot-check random historical checkpoints
- **Monthly:** Full verification against all checkpoints
- **Incident:** Immediate verification if tampering suspected

---

## Incident Response

### Detecting Tampering

```bash
# Compare current state to last known-good checkpoint
python -m app.services.audit_checkpoint compare /var/tenderguard/audit_checkpoints/audit_checkpoint_<last_good>.json

# Output shows discrepancies
{
  "comparison_valid": false,
  "discrepancies": [
    {
      "type": "hash_mismatch",
      "block_id": 1523,
      "detail": "Block hash does not match checkpoint"
    },
    {
      "type": "blocks_deleted",
      "checkpoint_count": 15234,
      "current_count": 15200,
      "detail": "34 blocks deleted since checkpoint"
    }
  ]
}
```

### Response Steps

1. **Isolate System** - Disconnect database from application
2. **Preserve Evidence** - Take database snapshot for forensics
3. **Identify Scope** - Use checkpoints to find first tampered block
4. **Restore from Checkpoint** - Restore database to last known-good state
5. **Investigate** - Determine how unauthorized access occurred
6. **Remediate** - Fix security vulnerabilities
7. **Report** - Document incident per compliance requirements

---

## API Reference

### POST /api/v1/audit/checkpoint/export

Create new checkpoint (admin only).

**Request:**
```json
{
  "reason": "manual"  // or "scheduled", "incident", etc.
}
```

**Response:**
```json
{
  "checkpoint_file": "/var/tenderguard/audit_checkpoints/...",
  "checkpoint_id": "20260831_120000_manual",
  "total_blocks": 15234,
  "chain_head_hash": "a3f5e8d9...",
  "signature": "8c2a4f1e...",
  "timestamp": "2026-08-31T12:00:00Z"
}
```

---

### GET /api/v1/audit/checkpoint/list

List all checkpoints.

**Response:**
```json
{
  "checkpoints": [
    {
      "file": "audit_checkpoint_20260831_120000_scheduled.json",
      "valid": true,
      "timestamp": "2026-08-31T12:00:00Z",
      "total_blocks": 15234,
      "file_size_bytes": 12456
    }
  ]
}
```

---

### POST /api/v1/audit/checkpoint/verify

Verify checkpoint integrity.

**Request:**
```json
{
  "checkpoint_file": "/var/tenderguard/audit_checkpoints/audit_checkpoint_20260831_120000_scheduled.json"
}
```

**Response:**
```json
{
  "valid": true,
  "signature_valid": true,
  "checkpoint_id": "20260831_120000_scheduled",
  "total_blocks": 15234
}
```

---

### POST /api/v1/audit/checkpoint/compare

Compare chain to checkpoint.

**Request:**
```json
{
  "checkpoint_file": "/var/tenderguard/audit_checkpoints/audit_checkpoint_20260831_120000_scheduled.json"
}
```

**Response:**
```json
{
  "comparison_valid": true,
  "discrepancies": [],
  "blocks_added_since_checkpoint": 613
}
```

---

## Limitations

1. **Key Security** - Current implementation uses JWT_SECRET_KEY. Production should use HSM.
2. **Storage Security** - Filesystem permissions prevent modification, but physical access could compromise.
3. **Checkpoint Frequency** - Only provides assurance back to last checkpoint time.
4. **Block Sample** - Only last 10 blocks included; full chain not stored (by design for size).

---

## Future Enhancements

- [ ] Integration with blockchain (Ethereum, Hyperledger) for public verification
- [ ] HSM integration for production key management
- [ ] Automated off-site replication to cloud storage
- [ ] Real-time streaming checkpoints (continuous export)
- [ ] Multi-signature verification (require multiple keys)
- [ ] Merkle tree proofs for efficient verification
- [ ] Webhook notifications on tampering detection

---

**Document Version:** 1.0  
**Last Updated:** August 31, 2026  
**Security Classification:** Internal Use
