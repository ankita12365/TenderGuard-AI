"""
Collusion Network, Bipartite Projection & BFS/DFS Graph Exploration Endpoints.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.services import collusion_graph as collusion_svc

router = APIRouter()


@router.get("/graph")
def get_collusion_network_graph(
    department: Optional[str] = Query(None),
    min_co_bids: int = Query(1, ge=1, le=20),
    time_decay: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Return bipartite-projected co-bidding network with Jaccard similarity,
    degree centrality, Louvain communities, temporal drift, and edge provenance.
    """
    return collusion_svc.build_collusion_network(
        db, department=department, min_co_bids=min_co_bids, time_decay=time_decay
    )


@router.get("/emerging-cartels")
def get_emerging_cartels(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> list[dict[str, Any]]:
    network = collusion_svc.build_collusion_network(db, min_co_bids=1)
    return network.get("emerging_cartels", [])


@router.get("/explore")
def explore_vendor_network(
    start_vendor_id: int = Query(..., ge=1),
    mode: str = Query("bfs", description="bfs | dfs"),
    max_depth: int = Query(3, ge=1, le=5),
    department: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    """Run BFS or DFS traversal from a starting vendor up to `max_depth` hops."""
    return collusion_svc.explore_collusion_subgraph(
        db,
        start_vendor_id=start_vendor_id,
        mode=mode,
        max_depth=max_depth,
        department=department,
    )


@router.get("/timeline")
def get_collusion_timeline(
    department: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    vendor_ids: Optional[str] = Query(None, description="Comma-separated vendor IDs"),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    """Chronological timeline of awards, winner rotation cycles, and relationship formation."""
    from datetime import datetime
    s_dt = datetime.fromisoformat(start_date) if start_date else None
    e_dt = datetime.fromisoformat(end_date) if end_date else None
    v_list = [int(x.strip()) for x in vendor_ids.split(",") if x.strip().isdigit()] if vendor_ids else None
    return collusion_svc.build_collusion_timeline(
        db,
        department=department,
        start_date=s_dt,
        end_date=e_dt,
        vendor_ids=v_list,
    )
