"""
Collusion Network & Temporal Cartel Drift Endpoints.
"""
from __future__ import annotations
from typing import Any, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.services import collusion_graph as collusion_svc

router = APIRouter()


@router.get("/graph")
def get_collusion_network_graph(
    department: Optional[str] = Query(None),
    min_co_bids: int = Query(1, ge=1, le=20),
    time_decay: bool = Query(True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Returns dynamic co-bidding network with Louvain communities and temporal cartel drift.
    """
    return collusion_svc.build_collusion_network(
        db, department=department, min_co_bids=min_co_bids, time_decay=time_decay
    )


@router.get("/emerging-cartels")
def get_emerging_cartels(
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """
    Returns flagged vendor pairs exhibiting temporal embedding convergence.
    """
    network = collusion_svc.build_collusion_network(db, min_co_bids=1)
    return network.get("emerging_cartels", [])
