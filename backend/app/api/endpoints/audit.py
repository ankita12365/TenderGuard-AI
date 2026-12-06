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
from app.services.audit import (
    record_event,
    repair_chain,
    seed_demo_audit_chain,
    simulate_tamper,
    verify_chain,
)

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
    seed_demo_audit_chain(db)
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
    seed_demo_audit_chain(db)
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
