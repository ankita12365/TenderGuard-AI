"""
Risk scoring endpoints.

GET  /api/v1/score/config          — current weights + params (read-only)
POST /api/v1/score/batch           — score many tenders at once
POST /api/v1/score/{tender_id}     — score one tender
GET  /api/v1/tenders/{id}/risk     — fetch stored RiskAssessment + explanation

Route order matters: /config and /batch are registered before /{tender_id}
so FastAPI does not try to parse "batch"/"config" as an integer tender_id.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.core.security import TokenPayload, get_current_user, require_admin
from app.models.tender import Tender
from app.models.risk_assessment import RiskAssessment
from app.services import scoring as scoring_svc
from app.services.explain import build_explanation, ExplanationResult, FactorBreakdown

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class FactorBreakdownSchema(BaseModel):
    factor:       str
    label:        str
    sub_score:    float
    weight:       float
    contribution: float
    description:  str
    is_primary:   bool

    model_config = {"from_attributes": True}


class ExplanationSchema(BaseModel):
    composite_score:  float
    risk_category:    str
    factor_breakdown: list[FactorBreakdownSchema]
    summary_sentence: str
    flagged_factors:  list[str]


class DataCompletenessSchema(BaseModel):
    """
    Signals how much usable data was available when scoring this tender.

    Fields
    ------
    has_bids                : At least one bid record exists.
    bid_count               : Number of bids found for this tender.
    has_vendor_relationships: At least one VendorRelationship row links
                              a bidder in this tender.
    has_description         : Tender description field is non-empty.
    has_estimated_value     : estimated_value is set and > 0.
    has_dates               : Both published_date and deadline are present.
    completeness_pct        : 0-100 score (each of 5 signals = 20 points).
    insufficient_data       : True when bid_count < 2 or completeness_pct < 40.
    """
    has_bids:                 bool
    bid_count:                int
    has_vendor_relationships: bool
    has_description:          bool
    has_estimated_value:      bool
    has_dates:                bool
    completeness_pct:         float
    insufficient_data:        bool


class RiskAssessmentResponse(BaseModel):
    id:                 int
    tender_id:          int
    risk_score:         float
    risk_category:      str
    model_version:      str
    explanation_json:   Optional[Any] = None   # raw dict for debugging
    data_completeness:  Optional[DataCompletenessSchema] = None

    model_config = {"from_attributes": True, "protected_namespaces": ()}

    @classmethod
    def from_orm_row(cls, ra: RiskAssessment) -> "RiskAssessmentResponse":
        explanation = None
        completeness: Optional[DataCompletenessSchema] = None
        if ra.explanation_json:
            try:
                raw = json.loads(ra.explanation_json)
            except (json.JSONDecodeError, ValueError):
                raw = ra.explanation_json
            explanation = raw
            # Extract data_completeness if the scorer embedded it
            if isinstance(raw, dict) and "data_completeness" in raw:
                try:
                    completeness = DataCompletenessSchema(**raw["data_completeness"])
                except Exception:
                    pass
        return cls(
            id                = ra.id,
            tender_id         = ra.tender_id,
            risk_score        = ra.risk_score,
            risk_category     = (
                ra.risk_category.value
                if hasattr(ra.risk_category, "value")
                else str(ra.risk_category)
            ),
            model_version     = ra.model_version,
            explanation_json  = explanation,
            data_completeness = completeness,
        )


class ExplainedRiskResponse(RiskAssessmentResponse):
    """Extended response returned by GET /tenders/{id}/risk — includes explanation."""
    explanation: Optional[ExplanationSchema] = None


class BatchScoreRequest(BaseModel):
    tender_ids: Optional[list[int]] = None
    rescore:    bool = False


class BatchScoreResponse(BaseModel):
    scored:   int
    skipped:  int
    results:  list[RiskAssessmentResponse]


class ScoringConfigResponse(BaseModel):
    weight_price_anomaly:           float
    weight_repeated_winner:         float
    weight_vendor_relation:         float
    repeated_winner_window:         int
    isolation_forest_contamination: float
    model_version:                  str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_explanation_schema(result: ExplanationResult) -> ExplanationSchema:
    return ExplanationSchema(
        composite_score  = result.composite_score,
        risk_category    = result.risk_category.value
                           if hasattr(result.risk_category, "value")
                           else str(result.risk_category),
        factor_breakdown = [
            FactorBreakdownSchema(
                factor       = f.factor,
                label        = f.label,
                sub_score    = f.sub_score,
                weight       = f.weight,
                contribution = f.contribution,
                description  = f.description,
                is_primary   = f.is_primary,
            )
            for f in result.factor_breakdown
        ],
        summary_sentence = result.summary_sentence,
        flagged_factors  = result.flagged_factors,
    )


# ---------------------------------------------------------------------------
# Fixed-path routes first (before /{tender_id} wildcard)
# ---------------------------------------------------------------------------

@router.get("/config", response_model=ScoringConfigResponse)
def get_scoring_config(current_user: TokenPayload = Depends(get_current_user)):
    """Read-only view of the current scoring weights and parameters."""
    return ScoringConfigResponse(
        weight_price_anomaly            = settings.SCORE_WEIGHT_PRICE_ANOMALY,
        weight_repeated_winner          = settings.SCORE_WEIGHT_REPEATED_WINNER,
        weight_vendor_relation          = settings.SCORE_WEIGHT_VENDOR_RELATION,
        repeated_winner_window          = settings.REPEATED_WINNER_WINDOW,
        isolation_forest_contamination  = settings.ISOLATION_FOREST_CONTAMINATION,
        model_version                   = settings.SCORING_MODEL_VERSION,
    )


@router.post("/batch", response_model=BatchScoreResponse)
def batch_score(
    payload: BatchScoreRequest = Body(default=BatchScoreRequest()),
    db:      Session           = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    """
    Score multiple tenders in one call.

    - Provide ``tender_ids`` to score a specific list.
    - Set ``rescore: true`` (no ``tender_ids``) to rescore every tender.
    - Omit both to score only tenders with no risk assessment yet.
    """
    if payload.tender_ids:
        ids_to_score = payload.tender_ids
    elif payload.rescore:
        ids_to_score = [row.id for row in db.query(Tender.id).all()]
    else:
        ids_to_score = [
            row.id for row in
            db.query(Tender.id).filter(Tender.risk_score.is_(None)).all()
        ]

    total   = len(ids_to_score)
    results = scoring_svc.batch_score(ids_to_score, db)
    scored  = len(results)

    return BatchScoreResponse(
        scored  = scored,
        skipped = total - scored,
        results = [RiskAssessmentResponse.from_orm_row(ra) for ra in results],
    )


# ---------------------------------------------------------------------------
# Wildcard route last
# ---------------------------------------------------------------------------

@router.post("/{tender_id}", response_model=RiskAssessmentResponse)
def score_tender(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin),
):
    """
    Score a single tender and persist a RiskAssessment row.
    Safe to call multiple times — each call creates a new versioned row.
    """
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail=f"Tender {tender_id} not found")

    ra = scoring_svc.score_tender(tender_id, db)
    if ra is None:
        raise HTTPException(status_code=500, detail="Scoring failed unexpectedly")

    return RiskAssessmentResponse.from_orm_row(ra)


# ---------------------------------------------------------------------------
# GET /tenders/{id}/risk — mounted on /tenders prefix in routes.py
# Returns the richest response: raw assessment + fully built explanation
# ---------------------------------------------------------------------------

risk_router = APIRouter()


@risk_router.get("/{tender_id}/risk", response_model=ExplainedRiskResponse)
def get_tender_risk(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Fetch the most recent RiskAssessment for a tender, plus the full
    plain-language explanation with ranked factor breakdown and summary
    sentence.

    404 if no assessment exists yet — POST /api/v1/score/{tender_id} first.
    """
    ra = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.tender_id == tender_id)
        .order_by(RiskAssessment.id.desc())
        .first()
    )
    if not ra:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No risk assessment found for tender {tender_id}. "
                f"POST /api/v1/score/{tender_id} to generate one."
            ),
        )

    # Pull tender title + department for the summary sentence
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    title  = tender.title      if tender else None
    dept   = tender.department if tender else None

    explanation_result = build_explanation(ra.explanation_json, title, dept)

    base = RiskAssessmentResponse.from_orm_row(ra)
    return ExplainedRiskResponse(
        **base.model_dump(),
        explanation = _make_explanation_schema(explanation_result),
    )


@risk_router.get("/{tender_id}/counterfactual")
def get_tender_counterfactual(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Returns prescriptive counterfactual explanation and minimal perturbation directives
    for bringing this tender to statutory compliance.
    """
    from app.services.counterfactual import generate_counterfactual_explanation
    ra = db.query(RiskAssessment).filter(RiskAssessment.tender_id == tender_id).order_by(RiskAssessment.id.desc()).first()
    if not ra:
        raise HTTPException(status_code=404, detail="Risk assessment not found.")

    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    title = tender.title if tender else ""
    dept = tender.department if tender else ""

    explanation = build_explanation(ra.explanation_json, title, dept)
    sub_scores = {f.factor: f.sub_score for f in explanation.factor_breakdown}
    weights = {f.factor: f.weight for f in explanation.factor_breakdown}

    score_100 = round(ra.risk_score * 100.0, 2) if ra.risk_score <= 1.0 else round(ra.risk_score, 2)
    return generate_counterfactual_explanation(
        composite_score=score_100,
        sub_scores=sub_scores,
        weights=weights,
        tender_title=title,
        department=dept,
    )


class WhatIfRequest(BaseModel):
    base_scores: dict[str, float]
    adjustments: dict[str, Any]


@router.post("/what-if")
def calculate_what_if_recalculation(
    req: WhatIfRequest,
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Calculates live counterfactual recalculation based on simulated auditor levers.
    """
    from app.services.counterfactual import simulate_counterfactual_recalculation
    return simulate_counterfactual_recalculation(req.base_scores, req.adjustments)


@router.get("/model-metadata")
def get_trained_model_metadata(current_user: TokenPayload = Depends(get_current_user)):
    """
    Returns full evaluation metrics, confusion matrix, feature importances, and calibration.
    """
    from app.services.trained_model import model_service
    return model_service.get_metadata()


@router.get("/scenario-validation")
def get_scenario_validation_report(
    refresh: bool = False,
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Returns the real integration validation report across all 10 demo workbooks
    in sample_data/demo/ (generated by isolated DB ingestion + scoring).
    """
    import json
    from pathlib import Path

    report_path = Path(__file__).resolve().parents[3] / "ml" / "scenario_validation_report.json"
    if not refresh and report_path.exists():
        with open(report_path, "r", encoding="utf-8") as f:
            return json.load(f)

    from app.services.scenario_validator import run_all_scenarios
    return run_all_scenarios(save_report=True)


@router.get("/evaluation-lab")
def get_advanced_evaluation_lab(
    refresh: bool = False,
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Returns results from the 300-scenario Advanced Evaluation Laboratory
    spanning 10 challenging procurement edge-case categories.
    """
    import json
    from pathlib import Path

    report_path = Path(__file__).resolve().parents[3] / "ml" / "advanced_evaluation_lab.json"
    if not refresh and report_path.exists():
        with open(report_path, "r", encoding="utf-8") as f:
            return json.load(f)

    from app.services.evaluation_lab import run_advanced_evaluation_lab
    return run_advanced_evaluation_lab(save_report=True)

