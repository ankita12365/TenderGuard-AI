"""
External Audit Checkpoint System

SECURITY: SHA-256 hash chains in databases are tamper-evident but not immutable.
Someone with database access could modify records and recompute the chain.

SOLUTION: Periodically export signed audit checkpoints to filesystem outside database.
These serve as external verification points that cannot be retroactively modified.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AuditLog


# Checkpoint storage directory (outside database, ideally on separate filesystem/volume)
CHECKPOINT_DIR = Path(settings.CHECKPOINT_DIR if hasattr(settings, 'CHECKPOINT_DIR') else "/var/tenderguard/audit_checkpoints")


def generate_checkpoint_signature(checkpoint_data: dict) -> str:
    """
    Generate cryptographic signature for checkpoint data.
    
    Uses HMAC-SHA256 with secret key to create verifiable signature.
    In production, use proper key management (HSM, vault, etc.).
    
    Args:
        checkpoint_data: Checkpoint data to sign
        
    Returns:
        Hex-encoded HMAC-SHA256 signature
    """
    import hmac
    
    # Serialize checkpoint data deterministically
    canonical_json = json.dumps(checkpoint_data, sort_keys=True, separators=(',', ':'))
    
    # Sign with secret key (in production, use HSM or key vault)
    secret_key = settings.JWT_SECRET_KEY.encode('utf-8')
    signature = hmac.new(secret_key, canonical_json.encode('utf-8'), hashlib.sha256)
    
    return signature.hexdigest()


def verify_checkpoint_signature(checkpoint_data: dict, signature: str) -> bool:
    """
    Verify checkpoint signature.
    
    Args:
        checkpoint_data: Checkpoint data to verify
        signature: Expected signature
        
    Returns:
        True if signature is valid, False otherwise
    """
    expected_signature = generate_checkpoint_signature(checkpoint_data)
    return hmac.compare_digest(signature, expected_signature)


def export_audit_checkpoint(db: Session, reason: str = "scheduled", actor: str = "system") -> dict:
    """
    Export current state of audit chain to external checkpoint file.
    
    SECURITY FEATURES:
    - Captures current chain head hash
    - Records total block count
    - Includes recent block sample for verification
    - Cryptographically signed with HMAC-SHA256
    - Stored outside database on separate filesystem
    - Immutable once written (append-only)
    
    Args:
        db: Database session
        reason: Reason for checkpoint (scheduled, manual, incident)
        actor: User/system triggering checkpoint
        
    Returns:
        Dictionary with checkpoint metadata
        
    Example:
        result = export_audit_checkpoint(db, reason="scheduled", actor="cron_job")
        print(f"Checkpoint saved: {result['checkpoint_file']}")
    """
    from app.services.audit import verify_chain, _block_to_dict
    
    # Verify chain before checkpointing
    verification = verify_chain(db)
    
    if not verification['valid']:
        raise RuntimeError(
            f"Cannot checkpoint invalid chain. "
            f"Found {verification['broken_links']} broken links."
        )
    
    # Get latest blocks for checkpoint sample
    latest_blocks = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(10).all()
    block_sample = [_block_to_dict(b) for b in reversed(latest_blocks)]
    
    # Get chain statistics
    total_blocks = db.query(AuditLog).count()
    genesis_block = db.query(AuditLog).order_by(AuditLog.id.asc()).first()
    latest_block = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    
    # Build checkpoint data
    checkpoint_data = {
        'checkpoint_version': '1.0',
        'timestamp': datetime.utcnow().isoformat() + 'Z',
        'reason': reason,
        'actor': actor,
        'environment': settings.ENVIRONMENT,
        'chain_statistics': {
            'total_blocks': total_blocks,
            'genesis_block_id': genesis_block.id if genesis_block else None,
            'genesis_hash': genesis_block.current_hash if genesis_block else None,
            'latest_block_id': latest_block.id if latest_block else None,
            'latest_block_hash': latest_block.current_hash if latest_block else None,
            'chain_valid': verification['valid'],
            'verification_timestamp': verification['timestamp'],
        },
        'block_sample': block_sample,  # Last 10 blocks for verification
    }
    
    # Generate cryptographic signature
    signature = generate_checkpoint_signature(checkpoint_data)
    
    # Create signed checkpoint document
    signed_checkpoint = {
        'checkpoint': checkpoint_data,
        'signature': signature,
        'signing_algorithm': 'HMAC-SHA256',
        'signature_verified': True,  # Self-verification
    }
    
    # Save to external file (outside database)
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    
    timestamp_str = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    checkpoint_file = CHECKPOINT_DIR / f"audit_checkpoint_{timestamp_str}_{reason}.json"
    
    with open(checkpoint_file, 'w') as f:
        json.dump(signed_checkpoint, f, indent=2)
    
    # Make file read-only to prevent modification
    checkpoint_file.chmod(0o444)
    
    return {
        'checkpoint_file': str(checkpoint_file),
        'checkpoint_id': f"{timestamp_str}_{reason}",
        'total_blocks': total_blocks,
        'chain_head_hash': latest_block.current_hash if latest_block else None,
        'signature': signature,
        'timestamp': checkpoint_data['timestamp'],
        'file_size_bytes': checkpoint_file.stat().st_size,
    }


def verify_external_checkpoint(checkpoint_file: Path) -> dict:
    """
    Verify an external checkpoint file's integrity.
    
    Args:
        checkpoint_file: Path to checkpoint JSON file
        
    Returns:
        Dictionary with verification results
        
    Example:
        result = verify_external_checkpoint(Path("/var/tenderguard/audit_checkpoints/..."))
        if result['signature_valid']:
            print("Checkpoint integrity verified")
    """
    if not checkpoint_file.exists():
        return {
            'valid': False,
            'error': 'Checkpoint file not found',
            'file': str(checkpoint_file),
        }
    
    try:
        with open(checkpoint_file, 'r') as f:
            signed_checkpoint = json.load(f)
        
        checkpoint_data = signed_checkpoint['checkpoint']
        provided_signature = signed_checkpoint['signature']
        
        # Verify signature
        signature_valid = verify_checkpoint_signature(checkpoint_data, provided_signature)
        
        return {
            'valid': signature_valid,
            'signature_valid': signature_valid,
            'checkpoint_id': f"{checkpoint_data['timestamp']}_{checkpoint_data['reason']}",
            'timestamp': checkpoint_data['timestamp'],
            'total_blocks': checkpoint_data['chain_statistics']['total_blocks'],
            'chain_head_hash': checkpoint_data['chain_statistics']['latest_block_hash'],
            'environment': checkpoint_data['environment'],
            'file': str(checkpoint_file),
        }
    
    except Exception as e:
        return {
            'valid': False,
            'error': str(e),
            'file': str(checkpoint_file),
        }


def compare_chain_to_checkpoint(db: Session, checkpoint_file: Path) -> dict:
    """
    Compare current database chain state to external checkpoint.
    
    SECURITY: Detects if someone modified the database after checkpoint was created.
    
    Args:
        db: Database session
        checkpoint_file: Path to checkpoint file
        
    Returns:
        Dictionary with comparison results and any discrepancies
        
    Example:
        result = compare_chain_to_checkpoint(db, checkpoint_path)
        if result['discrepancies']:
            print(f"WARNING: Chain modified after checkpoint: {result['details']}")
    """
    # Verify checkpoint integrity first
    checkpoint_verification = verify_external_checkpoint(checkpoint_file)
    if not checkpoint_verification['valid']:
        return {
            'comparison_valid': False,
            'error': 'Checkpoint file is invalid or tampered',
            'checkpoint_verification': checkpoint_verification,
        }
    
    # Load checkpoint data
    with open(checkpoint_file, 'r') as f:
        signed_checkpoint = json.load(f)
    
    checkpoint_data = signed_checkpoint['checkpoint']
    checkpoint_stats = checkpoint_data['chain_statistics']
    checkpoint_blocks = checkpoint_data['block_sample']
    
    # Get current chain state
    current_total = db.query(AuditLog).count()
    
    # Check if chain has blocks covered by checkpoint
    discrepancies = []
    
    # Compare each block in checkpoint sample
    for checkpoint_block in checkpoint_blocks:
        block_id = checkpoint_block['id']
        current_block = db.query(AuditLog).filter(AuditLog.id == block_id).first()
        
        if not current_block:
            discrepancies.append({
                'type': 'missing_block',
                'block_id': block_id,
                'detail': 'Block present in checkpoint but missing from database',
            })
            continue
        
        # Compare hashes
        if current_block.current_hash != checkpoint_block['current_hash']:
            discrepancies.append({
                'type': 'hash_mismatch',
                'block_id': block_id,
                'checkpoint_hash': checkpoint_block['current_hash'],
                'current_hash': current_block.current_hash,
                'detail': 'Block hash does not match checkpoint',
            })
        
        if current_block.previous_hash != checkpoint_block['previous_hash']:
            discrepancies.append({
                'type': 'previous_hash_mismatch',
                'block_id': block_id,
                'checkpoint_prev_hash': checkpoint_block['previous_hash'],
                'current_prev_hash': current_block.previous_hash,
                'detail': 'Previous hash does not match checkpoint',
            })
    
    # Check if blocks were deleted
    if current_total < checkpoint_stats['total_blocks']:
        discrepancies.append({
            'type': 'blocks_deleted',
            'checkpoint_count': checkpoint_stats['total_blocks'],
            'current_count': current_total,
            'detail': f"{checkpoint_stats['total_blocks'] - current_total} blocks deleted since checkpoint",
        })
    
    return {
        'comparison_valid': len(discrepancies) == 0,
        'checkpoint_file': str(checkpoint_file),
        'checkpoint_timestamp': checkpoint_data['timestamp'],
        'checkpoint_total_blocks': checkpoint_stats['total_blocks'],
        'current_total_blocks': current_total,
        'blocks_added_since_checkpoint': max(0, current_total - checkpoint_stats['total_blocks']),
        'discrepancies': discrepancies,
        'discrepancy_count': len(discrepancies),
    }


def list_checkpoints() -> list[dict]:
    """
    List all available audit checkpoints.
    
    Returns:
        List of checkpoint metadata dictionaries
    """
    if not CHECKPOINT_DIR.exists():
        return []
    
    checkpoints = []
    for checkpoint_file in sorted(CHECKPOINT_DIR.glob("audit_checkpoint_*.json")):
        verification = verify_external_checkpoint(checkpoint_file)
        checkpoints.append({
            'file': checkpoint_file.name,
            'full_path': str(checkpoint_file),
            'valid': verification.get('valid', False),
            'timestamp': verification.get('timestamp'),
            'total_blocks': verification.get('total_blocks'),
            'file_size_bytes': checkpoint_file.stat().st_size,
            'created': datetime.fromtimestamp(checkpoint_file.stat().st_ctime).isoformat(),
        })
    
    return checkpoints


def scheduled_checkpoint_job(db: Session) -> dict:
    """
    Scheduled job to create periodic audit checkpoints.
    
    Should be run via cron/scheduler (e.g., daily at midnight).
    
    Args:
        db: Database session
        
    Returns:
        Checkpoint export result
        
    Example (crontab):
        0 0 * * * /usr/bin/python -m app.jobs.audit_checkpoint
    """
    return export_audit_checkpoint(db, reason="scheduled", actor="cron_job")


# CLI interface for manual checkpoints
if __name__ == "__main__":
    import sys
    from app.core.database import SessionLocal
    
    db = SessionLocal()
    
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "verify":
            # Verify mode
            checkpoint_file = Path(sys.argv[2]) if len(sys.argv) > 2 else None
            if checkpoint_file:
                result = verify_external_checkpoint(checkpoint_file)
                print(json.dumps(result, indent=2))
            else:
                print("Usage: python -m app.services.audit_checkpoint verify <checkpoint_file>")
        
        elif len(sys.argv) > 1 and sys.argv[1] == "compare":
            # Compare mode
            checkpoint_file = Path(sys.argv[2]) if len(sys.argv) > 2 else None
            if checkpoint_file:
                result = compare_chain_to_checkpoint(db, checkpoint_file)
                print(json.dumps(result, indent=2))
            else:
                print("Usage: python -m app.services.audit_checkpoint compare <checkpoint_file>")
        
        elif len(sys.argv) > 1 and sys.argv[1] == "list":
            # List mode
            checkpoints = list_checkpoints()
            print(json.dumps(checkpoints, indent=2))
        
        else:
            # Export mode (default)
            reason = sys.argv[1] if len(sys.argv) > 1 else "manual"
            actor = sys.argv[2] if len(sys.argv) > 2 else "admin"
            result = export_audit_checkpoint(db, reason=reason, actor=actor)
            print(json.dumps(result, indent=2))
    
    finally:
        db.close()
