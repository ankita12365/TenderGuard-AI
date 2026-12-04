"""
Audit & Cryptographic Blockchain Integrity Endpoints.
"""
from __future__ import annotations
from typing import Any, Optional
from fastapi import APIRouter, Depends, Query, Body
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.services import audit as audit_svc

router = APIRouter()


@router.get("/ledger")
def get_audit_ledger(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Returns recent verified blocks on the tamper-evident ledger."""
    # Seed initial demo chain if empty
    audit_svc.seed_demo_audit_chain(db)
    verification = audit_svc.verify_chain(db)
    return {
        "status": "ok",
        "is_chain_intact": verification["is_valid"],
        "total_blocks": verification["total_blocks"],
        "head_hash": verification["head_hash"],
        "genesis_hash": verification["genesis_hash"],
        "last_verified_at": verification["last_verified_at"],
        "corrupted_block_id": verification["corrupted_block_id"],
        "corruption_reason": verification["corruption_reason"],
        "blocks": verification["blocks"][-limit:],
    }


@router.post("/verify")
def verify_ledger_integrity(db: Session = Depends(get_db)) -> dict[str, Any]:
    """
    Executes sequential SHA-256 cryptographic proof verification over all ledger blocks.
    """
    audit_svc.seed_demo_audit_chain(db)
    result = audit_svc.verify_chain(db)
    return result


@router.post("/simulate-tamper")
def simulate_ledger_tampering(
    block_id: Optional[int] = Body(None, embed=True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Demonstrates tamper detection by corrupting a historical block record.
    """
    audit_svc.seed_demo_audit_chain(db)
    target_id = block_id or 1
    return audit_svc.simulate_tamper(target_id, db)


@router.post("/repair")
def repair_ledger_chain(db: Session = Depends(get_db)) -> dict[str, Any]:
    """
    Heals and re-seals cryptographic hashes from the genesis block forward.
    """
    return audit_svc.repair_chain(db)
