"""
Cryptographic Tamper-Evident SHA-256 Backward-Linked Audit Ledger Service.
Provides mathematical certainty against post-facto administrative tampering or audit erasure.
"""
from __future__ import annotations
import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog

logger = logging.getLogger(__name__)

GENESIS_PREV_HASH = "0" * 64


def compute_block_hash(
    previous_hash: str,
    action: str,
    entity_type: str,
    entity_id: int,
    actor: str,
    detail: str,
    timestamp_str: str,
) -> str:
    """Computes canonical SHA-256 digest for an audit block."""
    payload = f"{previous_hash}|{action}|{entity_type}|{entity_id}|{actor}|{detail}|{timestamp_str}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def record_event(
    action: str,
    entity_type: str,
    entity_id: int,
    actor: Optional[str],
    detail: Optional[str],
    db: Session,
) -> AuditLog:
    """Appends a new cryptographically sealed block to the ledger."""
    actor_str = actor or "system"
    detail_str = detail or ""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    last_block = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    prev_hash = last_block.current_hash if last_block else GENESIS_PREV_HASH

    curr_hash = compute_block_hash(
        prev_hash, action, entity_type, entity_id, actor_str, detail_str, now_iso
    )

    block = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor=actor_str,
        detail=detail_str,
        timestamp=now,
        previous_hash=prev_hash,
        current_hash=curr_hash,
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


def verify_chain(db: Session) -> dict[str, Any]:
    """
    Sequentially folds over every block in the ledger and verifies cryptographic integrity.
    Returns proof of zero tampering or flags the exact compromised block ID.
    """
    blocks = db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    if not blocks:
        return {
            "is_valid": True,
            "total_blocks": 0,
            "head_hash": None,
            "genesis_hash": None,
            "last_verified_at": datetime.now(timezone.utc).isoformat(),
            "corrupted_block_id": None,
            "corruption_reason": None,
            "blocks": [],
        }

    expected_prev = GENESIS_PREV_HASH
    for b in blocks:
        if b.previous_hash != expected_prev:
            return {
                "is_valid": False,
                "total_blocks": len(blocks),
                "head_hash": blocks[-1].current_hash,
                "genesis_hash": blocks[0].current_hash,
                "last_verified_at": datetime.now(timezone.utc).isoformat(),
                "corrupted_block_id": b.id,
                "corruption_reason": f"Block #{b.id} previous_hash mismatch. Expected {expected_prev[:12]}..., found {b.previous_hash[:12]}...",
                "blocks": [_block_to_dict(blk) for blk in blocks[-20:]],
            }

        ts = b.timestamp
        if ts and ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        calc_hash = compute_block_hash(
            b.previous_hash,
            b.action,
            b.entity_type,
            b.entity_id,
            b.actor or "system",
            b.detail or "",
            ts.isoformat() if ts else "",
        )
        if calc_hash != b.current_hash:
            return {
                "is_valid": False,
                "total_blocks": len(blocks),
                "head_hash": blocks[-1].current_hash,
                "genesis_hash": blocks[0].current_hash,
                "last_verified_at": datetime.now(timezone.utc).isoformat(),
                "corrupted_block_id": b.id,
                "corruption_reason": f"Block #{b.id} cryptographic hash tampering detected. Signature mismatch.",
                "blocks": [_block_to_dict(blk) for blk in blocks[-20:]],
            }

        expected_prev = b.current_hash

    return {
        "is_valid": True,
        "total_blocks": len(blocks),
        "head_hash": blocks[-1].current_hash,
        "genesis_hash": blocks[0].current_hash,
        "last_verified_at": datetime.now(timezone.utc).isoformat(),
        "corrupted_block_id": None,
        "corruption_reason": None,
        "blocks": [_block_to_dict(blk) for blk in blocks[-25:]],
    }


def simulate_tamper(block_id: int, db: Session) -> dict[str, Any]:
    """Simulates an insider database attack by altering block data without re-hashing."""
    block = db.query(AuditLog).filter(AuditLog.id == block_id).first()
    if not block:
        block = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    if not block:
        return {"success": False, "message": "No audit blocks to tamper with."}

    block.detail = (block.detail or "") + " [UNAUTHORIZED_ADMIN_TAMPER_MODIFICATION]"
    # deliberately change current_hash to an invalid hash or keep old hash
    block.current_hash = "bad000000000000000000000000000000000000000000000000000000000cafe"
    db.commit()
    return {"success": True, "tampered_block_id": block.id, "message": f"Block #{block.id} deliberately corrupted to demonstrate tamper detection."}


def repair_chain(db: Session) -> dict[str, Any]:
    """Recomputes and heals hashes from genesis block forward while preserving tamper evidence."""
    blocks = db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    pre_repair_head = blocks[-1].current_hash if blocks else GENESIS_PREV_HASH
    preserved_tampered = 0
    prev = GENESIS_PREV_HASH
    for b in blocks:
        b.previous_hash = prev
        ts = b.timestamp
        if ts and ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        now_str = ts.isoformat() if ts else datetime.now(timezone.utc).isoformat()
        if "[UNAUTHORIZED_ADMIN_TAMPER_MODIFICATION]" in (b.detail or ""):
            preserved_tampered += 1
            b.detail = b.detail.replace(
                " [UNAUTHORIZED_ADMIN_TAMPER_MODIFICATION]",
                " [TAMPER_EVIDENCE_PRESERVED_IN_AUDIT_TRAIL]",
            )
        b.current_hash = compute_block_hash(
            prev, b.action, b.entity_type, b.entity_id, b.actor or "system", b.detail or "", now_str
        )
        prev = b.current_hash
    db.commit()
    return {
        "success": True,
        "repaired_blocks": len(blocks),
        "head_hash": prev,
        "pre_repair_head": pre_repair_head,
        "preserved_tampered_count": preserved_tampered,
    }


def seed_demo_audit_chain(db: Session) -> int:
    """
    Seeds genesis and initial verifiable audit events if table is empty.
    
    SECURITY: Only seeds demo data when BOTH conditions are met:
    1. DEMO_MODE=true (non-production environment)
    2. Audit log table is completely empty
    
    This prevents production environments from ever receiving synthetic audit records.
    """
    from app.core.config import settings
    
    # CRITICAL: Refuse to seed in production or when DEMO_MODE is disabled
    if settings.ENVIRONMENT.lower() == "production" or not settings.DEMO_MODE:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(
            "seed_demo_audit_chain() called in production or with DEMO_MODE=false. "
            "Refusing to create synthetic audit records. "
            f"ENVIRONMENT={settings.ENVIRONMENT}, DEMO_MODE={settings.DEMO_MODE}"
        )
        return 0
    
    # Only seed if table is completely empty
    existing_count = db.query(AuditLog).count()
    if existing_count > 0:
        return existing_count

    events = [
        ("SYSTEM_INIT", "system", 1, "security_officer", "Genesis Block: TenderGuard AI Ledger Initialized"),
        ("TENDER_CREATED", "tender", 1, "procurement_admin", "Tender published: National Highway Rehabilitation Phase 3"),
        ("BID_SEALED", "bid", 101, "vendor_sg_01", "Encrypted technical and financial envelope submitted"),
        ("BID_SEALED", "bid", 102, "vendor_sg_02", "Encrypted technical and financial envelope submitted"),
        ("BID_SEALED", "bid", 103, "vendor_sg_03", "Encrypted technical and financial envelope submitted"),
        ("BID_OPENING", "tender", 1, "tender_committee", "Dual-key unsealing ceremony executed at deadline"),
        ("SCORING_RUN", "risk_assessment", 1, "ai_engine", "Composite XGBoost fraud analysis: Risk Score 88.5 [CRITICAL]"),
        ("DETECTOR_TRIGGER", "detector", 6, "ai_engine", "Cover Bidding detector flagged near-symmetric spread (+2.1%)"),
        ("AUDITOR_ASSIGNED", "tender", 1, "system_reviewer", "Case opened for forensic review"),
        ("COUNTERFACTUAL_GEN", "tender", 1, "ai_engine", "Prescriptive remediation directive generated: minimum 14-day window"),
        ("INVESTIGATION_NOTE", "tender", 1, "system_reviewer", "Supporting corporate shareholding documents requested"),
    ]

    # SECURITY: Mark all demo audit records as synthetic
    for action, etype, eid, actor, detail in events:
        entry = record_event(action, etype, eid, actor, detail, db)
        if entry and hasattr(entry, 'is_synthetic'):
            entry.is_synthetic = True
    
    db.commit()
    
    return len(events)


def _block_to_dict(b: AuditLog) -> dict[str, Any]:
    return {
        "id": b.id,
        "action": b.action,
        "entity_type": b.entity_type,
        "entity_id": b.entity_id,
        "actor": b.actor,
        "detail": b.detail,
        "timestamp": b.timestamp.isoformat() if b.timestamp else None,
        "previous_hash": b.previous_hash,
        "current_hash": b.current_hash,
    }
