"""
Audit & Cryptographic Audit Ledger Integrity Endpoints.
All ledger operations require authentication; tamper simulation and repair require admin.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user, require_admin
from app.models import AuditLog
from app.services.audit import (
    record_event,
    repair_chain,
    seed_demo_audit_chain,
    simulate_tamper,
    verify_chain,
)
from app.services.audit_checkpoint import (
    export_audit_checkpoint,
    list_checkpoints,
    verify_external_checkpoint,
    compare_chain_to_checkpoint,
)
from pathlib import Path

router = APIRouter()


class TamperRequest(BaseModel):
    block_id: Optional[int] = None


@router.get("/ledger")
def get_audit_ledger(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Fetch the cryptographic audit ledger and verify chain integrity."""
    # SECURITY: Read-only operation - never create artificial records
    res = verify_chain(db)
    res["blocks"] = res["blocks"][-limit:]
    res["blocks"].reverse()
    return res


@router.post("/verify")
def trigger_ledger_verification(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Perform cryptographic SHA-256 verification across the audit chain."""
    # SECURITY: Verification is read-only - never create artificial records
    return verify_chain(db)


@router.post("/simulate-tamper")
def trigger_tamper_simulation(
    req: TamperRequest,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    """
    Simulate a database tampering event to test SHA-256 verification.
    SECURITY: Only available in DEMO_MODE environments.
    """
    from app.core.config import settings
    if settings.ENVIRONMENT.lower() == "production" or not settings.DEMO_MODE:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Destructive audit operations are only available in isolated non-production demo mode (DEMO_MODE=true).",
        )
    
    # SECURITY: Only seed demo data in DEMO_MODE with explicit empty database
    if settings.DEMO_MODE and db.query(AuditLog).count() == 0:
        seed_demo_audit_chain(db)
    
    target_id = req.block_id or 4
    res = simulate_tamper(target_id, db)
    res["triggered_by"] = current_user.sub
    res["demo_mode"] = True
    return res


@router.post("/repair")
def trigger_chain_repair(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    """
    Repair tampered blocks and re-seal the SHA-256 hash chain.
    SECURITY: Only available in DEMO_MODE environments.
    """
    from app.core.config import settings
    if settings.ENVIRONMENT.lower() == "production" or not settings.DEMO_MODE:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Destructive audit operations are only available in isolated non-production demo mode (DEMO_MODE=true).",
        )
    
    res = repair_chain(db)
    record_event(
        action="CHAIN_REPAIRED",
        entity_type="audit_ledger",
        entity_id=0,
        actor=current_user.sub,
        detail=(
            f"Audit chain verified and repaired ({res.get('repaired_blocks', 0)} blocks) "
            f"[DEMO_MODE]. pre_repair_head={res.get('pre_repair_head', '')[:16]} "
            f"preserved_tamper_evidence={res.get('preserved_tampered_count', 0)}"
        ),
        db=db,
    )
    res["demo_mode"] = True
    return res


@router.post("/checkpoint/export")
def create_audit_checkpoint(
    reason: str = "manual",
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    """
    Export current audit chain state to external checkpoint file.
    
    SECURITY: Creates cryptographically signed, immutable checkpoint outside database.
    Provides tamper-evident record that cannot be retroactively modified.
    
    Only administrators can create checkpoints.
    """
    result = export_audit_checkpoint(db, reason=reason, actor=current_user.sub)
    
    # Log checkpoint creation to audit trail
    record_event(
        action="CHECKPOINT_EXPORTED",
        entity_type="audit_ledger",
        entity_id=0,
        actor=current_user.sub,
        detail=f"External audit checkpoint exported: {result['checkpoint_id']} ({result['total_blocks']} blocks)",
        db=db,
    )
    
    return result


@router.get("/checkpoint/list")
def get_checkpoint_list(
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    List all available external audit checkpoints.
    
    Returns metadata for all checkpoint files including verification status.
    """
    return {"checkpoints": list_checkpoints()}


@router.post("/checkpoint/verify")
def verify_checkpoint_file(
    checkpoint_file: str,
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Verify integrity of an external checkpoint file.
    
    Checks cryptographic signature to detect tampering.
    """
    checkpoint_path = Path(checkpoint_file)
    result = verify_external_checkpoint(checkpoint_path)
    return result


@router.post("/checkpoint/compare")
def compare_checkpoint_to_current(
    checkpoint_file: str,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Compare current database chain state to external checkpoint.
    
    SECURITY: Detects if audit chain was modified after checkpoint creation.
    Reports any discrepancies (modified hashes, deleted blocks, etc.).
    """
    checkpoint_path = Path(checkpoint_file)
    result = compare_chain_to_checkpoint(db, checkpoint_path)
    return result
