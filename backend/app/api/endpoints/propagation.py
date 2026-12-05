"""
Cross-Department Risk Contagion Propagation Endpoints.
"""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.services import propagation as prop_svc

router = APIRouter()


@router.get("/contagion")
def get_department_contagion_report(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Computes bipartite risk contagion and multi-jurisdictional super-spreader vendors.
    """
    return prop_svc.compute_cross_department_contagion(db)
