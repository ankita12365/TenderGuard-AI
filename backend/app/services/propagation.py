"""
Cross-Department Risk Contagion Propagation Engine.
Models systemic corruption spread across municipal departments through shared compromised vendors.

  Contagion(D_a -> D_b) = sum_{V in shared(D_a, D_b)} AvgRisk(V) * (Bids_V_in_Db / TotalBids_Db)
"""
from __future__ import annotations
import logging
from collections import defaultdict
from typing import Any
from sqlalchemy.orm import Session

from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.bid import Bid
from app.models.risk_assessment import RiskAssessment

logger = logging.getLogger(__name__)


def compute_cross_department_contagion(db: Session) -> dict[str, Any]:
    """Bipartite risk contagion between government departments."""

    # ── 1. Load data ──────────────────────────────────────────────────────────
    tenders  = db.query(Tender).filter(Tender.department.isnot(None)).all()
    t_map    = {t.id: t for t in tenders}

    bids     = db.query(Bid).all()
    vendors  = db.query(Vendor).all()
    v_map    = {v.id: v for v in vendors}

    assessments    = db.query(RiskAssessment).all()
    risk_by_tender = {ra.tender_id: ra.risk_score * 100 for ra in assessments}  # scale to 0-100

    # ── 2. Build vendor → department → risk list  ─────────────────────────────
    # vendor_dept_risks[v_id][dept] = list of risk scores for tenders in that dept
    vendor_dept_risks: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    # dept_vendor_bids[dept][v_id] = number of bids vendor placed in dept
    dept_vendor_bids:  dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    dept_total_bids:   dict[str, int] = defaultdict(int)

    for b in bids:
        t = t_map.get(b.tender_id)
        if not t or not t.department:
            continue
        dept = t.department
        v_id = b.vendor_id
        dept_vendor_bids[dept][v_id] += 1
        dept_total_bids[dept] += 1
        risk_val = risk_by_tender.get(b.tender_id)
        if risk_val is not None:
            vendor_dept_risks[v_id][dept].append(risk_val)

    # ── 3. Vendor average risk (across all their tenders) ────────────────────
    vendor_avg_risk: dict[int, float] = {}
    for v_id, d_risks in vendor_dept_risks.items():
        all_scores = [s for scores in d_risks.values() for s in scores]
        if all_scores:
            vendor_avg_risk[v_id] = sum(all_scores) / len(all_scores)

    departments = sorted(dept_total_bids.keys())
    if not departments:
        departments = sorted({t.department for t in tenders if t.department})[:12]

    # ── 4. Contagion matrix ───────────────────────────────────────────────────
    matrix = []
    high_risk_corridors = []

    for d_a in departments:
        row: dict[str, Any] = {"source_department": d_a, "targets": {}}
        vendors_in_a = set(dept_vendor_bids[d_a].keys())

        for d_b in departments:
            if d_a == d_b:
                row["targets"][d_b] = 0.0
                continue

            vendors_in_b = set(dept_vendor_bids[d_b].keys())
            shared        = vendors_in_a & vendors_in_b
            total_b       = max(1, dept_total_bids[d_b])

            score = 0.0
            for v_id in shared:
                v_risk  = vendor_avg_risk.get(v_id, 20.0)
                weight  = dept_vendor_bids[d_b][v_id] / total_b
                score  += v_risk * weight

            score_val = round(min(100.0, score), 2)
            row["targets"][d_b] = score_val

            if score_val >= 3.0:
                shared_names = [v_map[vid].name for vid in list(shared)[:3] if vid in v_map]
                high_risk_corridors.append({
                    "source":              d_a,
                    "target":              d_b,
                    "contagion_score":     score_val,
                    "shared_vendors_count": len(shared),
                    "shared_vendors":      shared_names,
                })

        matrix.append(row)

    # ── 5. Super-spreader vendors ─────────────────────────────────────────────
    super_spreaders = []
    for v_id, d_risks in vendor_dept_risks.items():
        depts_active = list(d_risks.keys())
        avg_risk     = vendor_avg_risk.get(v_id, 0.0)
        if len(depts_active) >= 2 and avg_risk >= 15.0:
            v_obj = v_map.get(v_id)
            super_spreaders.append({
                "vendor_id":         v_id,
                "vendor_name":       v_obj.name if v_obj else f"Vendor #{v_id}",
                "average_risk":      round(avg_risk, 1),
                "departments_count": len(depts_active),
                "active_departments": depts_active,
                "exposure_tier":     "CRITICAL" if avg_risk >= 60 and len(depts_active) >= 3 else "HIGH",
            })

    super_spreaders.sort(key=lambda x: (x["departments_count"], x["average_risk"]), reverse=True)
    high_risk_corridors.sort(key=lambda x: x["contagion_score"], reverse=True)

    # ── 6. Systemic fragility index ───────────────────────────────────────────
    all_scores    = [c["contagion_score"] for c in high_risk_corridors]
    avg_contagion = (sum(all_scores) / len(all_scores)) if all_scores else 0.0
    systemic_idx  = round(min(100.0, avg_contagion * 2.5), 1)

    return {
        "departments":             departments,
        "matrix":                  matrix,
        "high_risk_corridors":     high_risk_corridors[:10],
        "super_spreader_vendors":  super_spreaders[:10],
        "systemic_fragility_index": systemic_idx,
        "fragility_status":        (
            "ELEVATED" if systemic_idx >= 50
            else "MODERATE" if systemic_idx >= 20
            else "LOW"
        ),
        "summary": (
            f"Analysis of {len(departments)} departments detected "
            f"{len(super_spreaders)} super-spreader vendors and "
            f"{len(high_risk_corridors)} contamination corridors."
        ),
    }
