"""
Analytics endpoints — read-only aggregations over existing data.

All endpoints use SQL aggregations — no extra tables needed.

GET /api/v1/analytics/summary
    Total counts: tenders, vendors, bids, assessments, last-scored timestamp,
    breakdown of tenders by risk category and status.

GET /api/v1/analytics/trends
    Average risk score per (department, calendar-month) for the past 12 months.
    Used for the line chart and heatmap on the Auditor Risk Trends page.

GET /api/v1/analytics/vendor-leaderboard
    Top N vendors by aggregate risk exposure: for each vendor, sum the
    composite_score of all tenders they bid on, weighted by is_winner.
    Returns vendor_id, name, reg_number, total_bids, wins, avg_risk, max_risk.

GET /api/v1/analytics/similar-cases/{tender_id}
    Up to 3 other assessed tenders in the same category with the closest
    risk_score (by absolute diff), returned with their explanation summaries.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, text, cast, Integer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.models.tender          import Tender, TenderCategory
from app.models.bid             import Bid
from app.models.vendor          import Vendor
from app.models.vendor_relationship import VendorRelationship
from app.models.risk_assessment import RiskAssessment

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Response schemas ──────────────────────────────────────────────────────────

class AnalyticsSummary(BaseModel):
    total_tenders:     int
    total_vendors:     int
    total_bids:        int
    total_assessments: int
    last_scored_at:    Optional[str]
    risk_breakdown:    dict[str, int]   # {"low":N, "medium":N, "high":N, "critical":N}
    status_breakdown:  dict[str, int]
    unscored_count:    int
    flagged_contract_value: float = 0.0
    flagged_value_note: str = "Estimated contract value of tenders flagged for audit triage (not confirmed fraud loss)."


class TrendPoint(BaseModel):
    month:      str      # "2024-01"
    department: str
    avg_score:  float
    count:      int


class TrendsResponse(BaseModel):
    points:      list[TrendPoint]
    departments: list[str]
    months:      list[str]


class VendorLeaderboardEntry(BaseModel):
    vendor_id:   int
    name:        str
    reg_number:  str
    total_bids:  int
    wins:        int
    avg_risk:    float    # 0–100
    max_risk:    float    # 0–100
    departments: list[str]


class SimilarCase(BaseModel):
    tender_id:        int
    title:            str
    department:       Optional[str]
    risk_score:       float           # 0–1
    risk_category:    str
    summary_sentence: Optional[str]
    diff:             float           # abs score diff from the source tender


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/summary", response_model=AnalyticsSummary)
def get_summary(
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """System-wide counts and breakdowns."""
    total_tenders     = db.query(func.count(Tender.id)).scalar() or 0
    total_vendors     = db.query(func.count(Vendor.id)).scalar() or 0
    total_bids        = db.query(func.count(Bid.id)).scalar() or 0
    total_assessments = db.query(func.count(RiskAssessment.id)).scalar() or 0

    last_ra = (db.query(RiskAssessment.generated_at)
               .order_by(RiskAssessment.id.desc()).first())
    last_scored_at = last_ra[0].isoformat() if last_ra and last_ra[0] else None

    # Risk breakdown (from Tender.risk_score denorm)
    risk_breakdown = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    rows = db.query(Tender.risk_score).filter(Tender.risk_score.isnot(None)).all()
    for (s,) in rows:
        v = s * 100
        if v >= 76:   risk_breakdown["critical"] += 1
        elif v >= 51: risk_breakdown["high"]     += 1
        elif v >= 26: risk_breakdown["medium"]   += 1
        else:         risk_breakdown["low"]      += 1

    status_breakdown: dict[str, int] = {}
    for (st, cnt) in db.query(Tender.status, func.count(Tender.id)).group_by(Tender.status).all():
        key = st.value if hasattr(st, "value") else str(st)
        status_breakdown[key] = cnt

    unscored_count = db.query(func.count(Tender.id)).filter(Tender.risk_score.is_(None)).scalar() or 0
    flagged_contract_value = (
        db.query(func.coalesce(func.sum(Tender.estimated_value), 0.0))
        .filter(Tender.risk_score.isnot(None), Tender.risk_score >= 0.51)
        .scalar()
        or 0.0
    )

    return AnalyticsSummary(
        total_tenders          = total_tenders,
        total_vendors          = total_vendors,
        total_bids             = total_bids,
        total_assessments      = total_assessments,
        last_scored_at         = last_scored_at,
        risk_breakdown         = risk_breakdown,
        status_breakdown       = status_breakdown,
        unscored_count         = unscored_count,
        flagged_contract_value = round(float(flagged_contract_value), 2),
    )


@router.get("/trends", response_model=TrendsResponse)
def get_trends(
    months: int = Query(12, ge=1, le=36),
    db:     Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Average risk score per (department, month) over the last N months.
    Uses the most recent RiskAssessment per tender.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=months * 31)

    # Latest RA per tender
    subq = (
        db.query(
            RiskAssessment.tender_id,
            func.max(RiskAssessment.id).label("max_id"),
        )
        .group_by(RiskAssessment.tender_id)
        .subquery()
    )

    rows = (
        db.query(
            Tender.department,
            func.to_char(RiskAssessment.generated_at, "YYYY-MM").label("month"),
            func.avg(RiskAssessment.risk_score * 100).label("avg_score"),
            func.count(RiskAssessment.id).label("cnt"),
        )
        .join(subq, subq.c.max_id == RiskAssessment.id)
        .join(Tender, Tender.id == RiskAssessment.tender_id)
        .filter(RiskAssessment.generated_at >= cutoff)
        .filter(Tender.department.isnot(None))
        .group_by(Tender.department, "month")
        .order_by("month")
        .all()
    )

    points: list[TrendPoint] = []
    depts: set[str] = set()
    months_set: set[str] = set()
    for (dept, month, avg, cnt) in rows:
        if dept:
            points.append(TrendPoint(
                month      = month,
                department = dept,
                avg_score  = round(float(avg or 0), 2),
                count      = int(cnt),
            ))
            depts.add(dept)
            months_set.add(month)

    return TrendsResponse(
        points      = points,
        departments = sorted(depts),
        months      = sorted(months_set),
    )


@router.get("/vendor-leaderboard", response_model=list[VendorLeaderboardEntry])
def get_vendor_leaderboard(
    limit: int = Query(10, ge=1, le=50),
    db:    Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Top vendors by risk exposure: vendors whose bids appear on high-risk tenders.
    Score = average (risk_score * 100) across all tenders they bid on.
    """
    rows = (
        db.query(
            Vendor.id,
            Vendor.name,
            Vendor.registration_number,
            func.count(Bid.id).label("total_bids"),
            func.sum(cast(Bid.is_winner, Integer)).label("wins"),
            func.avg(Tender.risk_score * 100).label("avg_risk"),
            func.max(Tender.risk_score * 100).label("max_risk"),
        )
        .join(Bid,    Bid.vendor_id == Vendor.id)
        .join(Tender, Tender.id     == Bid.tender_id)
        .filter(Tender.risk_score.isnot(None))
        .group_by(Vendor.id, Vendor.name, Vendor.registration_number)
        .order_by(func.avg(Tender.risk_score * 100).desc())
        .limit(limit)
        .all()
    )

    results: list[VendorLeaderboardEntry] = []
    for (vid, name, reg, total, wins, avg, mx) in rows:
        # Fetch distinct departments for this vendor
        dept_rows = (
            db.query(Tender.department)
            .join(Bid, Bid.tender_id == Tender.id)
            .filter(Bid.vendor_id == vid, Tender.department.isnot(None))
            .distinct()
            .limit(3)
            .all()
        )
        depts = [r[0] for r in dept_rows if r[0]]

        results.append(VendorLeaderboardEntry(
            vendor_id   = vid,
            name        = name,
            reg_number  = reg,
            total_bids  = int(total or 0),
            wins        = int(wins or 0),
            avg_risk    = round(float(avg or 0), 2),
            max_risk    = round(float(mx  or 0), 2),
            departments = depts,
        ))

    return results


@router.get("/similar-cases/{tender_id}", response_model=list[SimilarCase])
def get_similar_cases(
    tender_id: int,
    limit:     int = Query(3, ge=1, le=10),
    db:        Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Find assessed tenders in the same category with the closest risk score.
    """
    source = db.query(Tender).filter(Tender.id == tender_id).first()
    if not source or source.risk_score is None:
        return []

    # Get the latest RA for source
    source_score = source.risk_score

    # Find tenders in same category (or any if category unknown), exclude self
    q = (
        db.query(
            Tender.id,
            Tender.title,
            Tender.department,
            Tender.risk_score,
            RiskAssessment.risk_category,
            RiskAssessment.explanation_json,
        )
        .join(RiskAssessment, RiskAssessment.tender_id == Tender.id)
        .filter(Tender.id != tender_id)
        .filter(Tender.risk_score.isnot(None))
    )
    if source.category:
        q = q.filter(Tender.category == source.category)

    all_rows = q.order_by(RiskAssessment.id.desc()).all()

    # De-dup by tender and pick closest diff
    seen: set[int] = set()
    candidates: list[tuple] = []
    for row in all_rows:
        if row[0] not in seen:
            seen.add(row[0])
            candidates.append(row)

    candidates.sort(key=lambda r: abs((r[3] or 0) - source_score))
    candidates = candidates[:limit]

    results: list[SimilarCase] = []
    for (tid, title, dept, rscore, rcat, expl_json) in candidates:
        summary = None
        if expl_json:
            try:
                expl = json.loads(expl_json)
                # Extract summary sentence from nested explanation if present
                summary = expl.get("summary_sentence")
                if not summary:
                    # Compute from composite_score
                    cs = expl.get("composite_score", 0)
                    summary = f"Score {cs:.0f}/100 — {expl.get('risk_category','').capitalize()} risk."
            except Exception:
                pass

        rcat_val = rcat.value if hasattr(rcat, "value") else str(rcat)
        results.append(SimilarCase(
            tender_id        = tid,
            title            = title,
            department       = dept,
            risk_score       = float(rscore or 0),
            risk_category    = rcat_val,
            summary_sentence = summary,
            diff             = round(abs(float(rscore or 0) - source_score), 4),
        ))

    return results


@router.get("/model-metadata")
def get_model_metadata(current_user: TokenPayload = Depends(get_current_user)) -> dict:
    """
    Returns real evaluation metrics (ROC-AUC, Precision, Recall, F1, CV score)
    and detector metrics for the Model Config UI.
    """
    from app.services.trained_model import model_service
    return model_service.get_metadata()


@router.get("/market-concentration")
def get_market_concentration_hhi(
    min_awards: int = Query(2, ge=2, le=50),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> list[dict]:
    """
    Herfindahl-Hirschman Index (HHI) market concentration analysis across
    comparable procurement segments (department + category).
    HHI scale: 0–10,000 (<1500 competitive, 1500–2500 moderate, >=2500 highly concentrated).
    """
    from collections import Counter, defaultdict

    rows = (
        db.query(
            Tender.department,
            Tender.category,
            Bid.vendor_id,
            Vendor.name,
            Bid.bid_amount,
        )
        .join(Bid, (Bid.tender_id == Tender.id) & (Bid.is_winner == True))  # noqa: E712
        .join(Vendor, Vendor.id == Bid.vendor_id)
        .all()
    )

    seg_winners: dict[tuple[str, str], Counter] = defaultdict(Counter)
    seg_values: dict[tuple[str, str], float] = defaultdict(float)
    vendor_names: dict[int, str] = {}

    for dept, cat, vid, vname, amt in rows:
        dept_s = dept or "Unspecified Department"
        cat_s = cat.value if hasattr(cat, "value") else str(cat or "other")
        seg_winners[(dept_s, cat_s)][vid] += 1
        seg_values[(dept_s, cat_s)] += float(amt or 0.0)
        vendor_names[vid] = vname

    out = []
    for (dept_s, cat_s), counts in seg_winners.items():
        total_awards = sum(counts.values())
        if total_awards < min_awards:
            continue
        hhi_10000 = sum(((cnt / total_awards) * 100.0) ** 2 for cnt in counts.values())
        hhi_01 = hhi_10000 / 10000.0
        top_vid, top_cnt = counts.most_common(1)[0]
        tier = (
            "highly_concentrated" if hhi_10000 >= 2500
            else "moderately_concentrated" if hhi_10000 >= 1500
            else "competitive"
        )
        out.append({
            "segment": f"{dept_s} · {cat_s}",
            "department": dept_s,
            "category": cat_s,
            "total_awards": total_awards,
            "unique_winners": len(counts),
            "hhi": round(hhi_10000, 1),
            "hhi_normalized": round(hhi_01, 4),
            "concentration_tier": tier,
            "top_vendor_id": top_vid,
            "top_vendor_name": vendor_names.get(top_vid, f"Vendor #{top_vid}"),
            "top_vendor_share_pct": round((top_cnt / total_awards) * 100.0, 1),
            "total_awarded_value": round(seg_values[(dept_s, cat_s)], 2),
        })

    out.sort(key=lambda x: (-x["hhi"], -x["total_awards"]))
    return out[:limit]


@router.get("/risk-heatmap")
def get_procurement_risk_heatmap(
    months: int = Query(6, ge=2, le=24),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
) -> dict:
    """
    Interactive Department × Month Procurement Risk Heatmap.
    Includes tender_count and scored coverage_pct per cell so small departments
    are not misleadingly compared against high-volume departments.
    """
    from collections import Counter, defaultdict

    q = db.query(Tender)
    if category and category.lower() != "all":
        q = q.filter(Tender.category == category.lower())
    if status and status.lower() != "all":
        q = q.filter(Tender.status == status.lower())
    tenders = q.all()
    if not tenders:
        return {"months": [], "departments": [], "cells": []}

    # Winner lookup per tender
    win_rows = (
        db.query(Bid.tender_id, Vendor.name)
        .join(Vendor, Vendor.id == Bid.vendor_id)
        .filter(Bid.is_winner == True)  # noqa: E712
        .all()
    )
    winner_by_tid = {tid: vname for tid, vname in win_rows}

    cell_tenders: dict[tuple[str, str], list[Tender]] = defaultdict(list)
    all_months: set[str] = set()
    all_depts: set[str] = set()

    for t in tenders:
        dt = t.published_date or t.created_at
        if not dt:
            continue
        m_key = dt.strftime("%Y-%m")
        dept_key = t.department or "Unspecified"
        all_months.add(m_key)
        all_depts.add(dept_key)
        cell_tenders[(dept_key, m_key)].append(t)

    sorted_months = sorted(all_months)[-months:]
    # Sort departments by total tender count desc (top 12 active departments)
    dept_totals = Counter()
    for (d, m), lst in cell_tenders.items():
        if m in sorted_months:
            dept_totals[d] += len(lst)
    sorted_depts = [d for d, _ in dept_totals.most_common(12)]

    cells = []
    for d in sorted_depts:
        for m in sorted_months:
            lst = cell_tenders.get((d, m), [])
            if not lst:
                continue
            scored = [t for t in lst if t.risk_score is not None]
            scores_100 = [float(t.risk_score * 100.0 if t.risk_score <= 1.0 else t.risk_score) for t in scored]
            avg_score = round(sum(scores_100) / len(scores_100), 1) if scores_100 else None
            flagged_val = sum(
                float(t.estimated_value or 0.0)
                for t in scored
                if (t.risk_score * 100.0 if t.risk_score <= 1.0 else t.risk_score) >= 51.0
            )
            factor_cnt: Counter = Counter()
            for t in lst:
                if t.anomaly_flags:
                    try:
                        for fl in json.loads(t.anomaly_flags):
                            factor_cnt[fl] += 1
                    except Exception:
                        pass
            contrib_vendors = sorted({winner_by_tid[t.id] for t in lst if t.id in winner_by_tid})[:6]
            top_t = sorted(
                lst,
                key=lambda x: -(float(x.risk_score or 0.0)),
            )[:5]
            cells.append({
                "department": d,
                "month": m,
                "avg_risk_score": avg_score,
                "tender_count": len(lst),
                "scored_count": len(scored),
                "coverage_pct": round((len(scored) / len(lst)) * 100.0, 1),
                "flagged_contract_value": round(flagged_val, 2),
                "dominant_factors": [k for k, _ in factor_cnt.most_common(3)],
                "contributing_vendors": contrib_vendors,
                "tenders": [
                    {
                        "tender_id": x.id,
                        "title": x.title,
                        "risk_score": round(float(x.risk_score * 100.0 if x.risk_score <= 1.0 else x.risk_score), 1) if x.risk_score is not None else None,
                        "estimated_value": x.estimated_value,
                        "winner_name": winner_by_tid.get(x.id),
                    }
                    for x in top_t
                ],
            })

    return {
        "months": sorted_months,
        "departments": sorted_depts,
        "cells": cells,
    }
