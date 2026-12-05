"""
Bid-Rigging Simulation & Calibration Endpoints.
"""
from __future__ import annotations
from typing import Any
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends
from app.core.security import TokenPayload, get_current_user
from app.services import simulator as sim_svc

router = APIRouter()


class SimulationRequest(BaseModel):
    scheme: str = Field("bid_rotation", description="bid_rotation | cover_bidding | complementary_bidding | price_suppression")
    num_vendors: int = Field(4, ge=2, le=10)
    num_tenders: int = Field(8, ge=2, le=25)
    noise_level: float = Field(0.15, ge=0.0, le=0.50)
    department: str = Field("Public Works & Transportation")


@router.post("/run")
def execute_bid_rigging_simulation(
    req: SimulationRequest,
    current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Executes a parametric bid-rigging simulation and returns detector performance curves.
    """
    return sim_svc.run_simulation(
        scheme=req.scheme,
        num_vendors=req.num_vendors,
        num_tenders=req.num_tenders,
        noise_level=req.noise_level,
        department=req.department,
    )
