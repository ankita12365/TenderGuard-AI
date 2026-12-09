"""
Integration & Unit Tests for Features 1–7 (Section 6) — TenderGuard AI.
"""
from __future__ import annotations

import io
from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bid, BoqItem, Tender, Vendor, VendorRelationship


def test_feature1_intelligent_tender_comparison_and_feature6_assistant(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    v1 = Vendor(name="RoadWorks A", registration_number="REG-CMP-1", directors='["Alice"]', address="10 Main St", source="user_upload")
    v2 = Vendor(name="RoadWorks B", registration_number="REG-CMP-2", directors='["Alice"]', address="10 Main St", source="user_upload")
    v3 = Vendor(name="CivilWorks C", registration_number="REG-CMP-3", directors='["Bob"]', address="99 Oak Rd", source="user_upload")
    db_session.add_all([v1, v2, v3])
    db_session.flush()

    t1 = Tender(
        title="Road Development Phase 1", department="PWD", category="construction",
        estimated_value=4_500_000, description="Asphalt resurfacing and drainage culverts.",
        published_date=datetime(2025, 1, 10, tzinfo=timezone.utc),
        deadline=datetime(2025, 2, 10, tzinfo=timezone.utc), status="awarded", source="user_upload",
    )
    t2 = Tender(
        title="Road Development Phase 2", department="PWD", category="construction",
        estimated_value=4_700_000, description="Asphalt resurfacing and drainage culverts extension.",
        published_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
        deadline=datetime(2025, 4, 1, tzinfo=timezone.utc), status="awarded", source="user_upload",
    )
    db_session.add_all([t1, t2])
    db_session.flush()

    db_session.add_all([
        Bid(tender_id=t1.id, vendor_id=v1.id, bid_amount=4_400_000, is_winner=True, source="user_upload"),
        Bid(tender_id=t1.id, vendor_id=v2.id, bid_amount=4_470_000, is_winner=False, source="user_upload"),
        Bid(tender_id=t1.id, vendor_id=v3.id, bid_amount=5_100_000, is_winner=False, source="user_upload"),
        Bid(tender_id=t2.id, vendor_id=v2.id, bid_amount=4_600_000, is_winner=True, source="user_upload"),
        Bid(tender_id=t2.id, vendor_id=v1.id, bid_amount=4_680_000, is_winner=False, source="user_upload"),
        Bid(tender_id=t2.id, vendor_id=v3.id, bid_amount=5_300_000, is_winner=False, source="user_upload"),
        VendorRelationship(vendor_a_id=v1.id, vendor_b_id=v2.id, relationship_type="shared_director", confidence_score=0.95, first_observed=date(2023, 1, 1), source="user_upload"),
    ])
    db_session.commit()

    client.post(f"/api/v1/score/{t1.id}", headers=auth_headers)
    client.post(f"/api/v1/score/{t2.id}", headers=auth_headers)

    r_cmp = client.get(f"/api/v1/tenders/compare?tender_ids={t1.id},{t2.id}", headers=auth_headers)
    assert r_cmp.status_code == 200, r_cmp.text
    cmp_d = r_cmp.json()
    assert len(cmp_d["tenders"]) == 2
    assert len(cmp_d["common_vendors"]) == 3
    assert len(cmp_d["shared_relationships"]) == 1
    assert cmp_d["max_document_similarity"] > 0.4

    r_ast = client.post(
        f"/api/v1/tenders/{t1.id}/assistant",
        headers=auth_headers,
        json={"question": "Why was this tender flagged?"},
    )
    assert r_ast.status_code == 200
    ast = r_ast.json()
    assert ast["grounding_guarantee"] == "grounded_in_db_and_verified_detectors_only"
    assert len(ast["supporting_records"]["bid_ids"]) == 3
    assert len(ast["supporting_records"]["relationship_ids"]) == 1


def test_feature2_timeline_and_feature3_heatmap(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    vendors = [Vendor(name=f"RotV-{i}", registration_number=f"REG-ROT-{i}", directors=f'["D{i}"]', source="user_upload") for i in range(3)]
    db_session.add_all(vendors)
    db_session.flush()
    for i in range(6):
        t = Tender(
            title=f"Rot Tender {i}", department="Transport", category="infrastructure",
            estimated_value=1_000_000, published_date=datetime(2025, 1 + i, 10, tzinfo=timezone.utc),
            deadline=datetime(2025, 1 + i, 25, tzinfo=timezone.utc), status="awarded",
            risk_score=0.65, source="user_upload",
        )
        db_session.add(t)
        db_session.flush()
        w_idx = i % 3
        for j, v in enumerate(vendors):
            db_session.add(Bid(tender_id=t.id, vendor_id=v.id, bid_amount=980_000 + j * 15_000, is_winner=(j == w_idx), source="user_upload"))
    db_session.commit()

    r_tl = client.get("/api/v1/collusion/timeline?department=Transport", headers=auth_headers)
    assert r_tl.status_code == 200
    tl = r_tl.json()
    assert tl["awarded_tenders_count"] == 6
    assert tl["rotation_analysis"]["detected"] is True
    assert tl["rotation_analysis"]["period"] == 3
    assert "p_value" in tl["rotation_analysis"]

    r_hm = client.get("/api/v1/analytics/risk-heatmap?months=12", headers=auth_headers)
    assert r_hm.status_code == 200
    hm = r_hm.json()
    assert "Transport" in hm["departments"]
    assert any(c["department"] == "Transport" and c["coverage_pct"] == 100.0 for c in hm["cells"])


def test_feature4_boq_ingest_and_analysis_and_feature5_lifecycle(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    v1 = Vendor(name="Vendor A", registration_number="V-BOQ-1", source="user_upload")
    v2 = Vendor(name="Vendor B", registration_number="V-BOQ-2", source="user_upload")
    t = Tender(
        title="BOQ Canal Works", department="Water", category="construction",
        estimated_value=1_000_000, status="awarded", award_amount=1_000_000, source="user_upload",
    )
    db_session.add_all([v1, v2, t])
    db_session.flush()
    db_session.commit()

    csv_boq = (
        "tender_id,vendor_id,item_code,item_description,quantity,unit,unit_price,benchmark_price,total_amount,currency\n"
        f"{t.id},V-BOQ-1,ITEM-001,Portland Cement,500,bag,385,380,192500,INR\n"
        f"{t.id},V-BOQ-1,ITEM-002,Excavation,300,m3,460,450,138000,INR\n"
        f"{t.id},V-BOQ-2,ITEM-001,Portland Cement,500,bag,390,380,195000,INR\n"
        f"{t.id},V-BOQ-2,ITEM-002,Excavation,300,m3,920,450,276000,INR\n"
    )
    r_up = client.post(
        "/api/v1/ingest/csv?sheet=boq_items",
        headers=auth_headers,
        files={"file": ("boq_items.csv", io.BytesIO(csv_boq.encode()), "text/csv")},
    )
    assert r_up.status_code == 200, r_up.text

    r_boq = client.get(f"/api/v1/tenders/{t.id}/boq-analysis", headers=auth_headers)
    assert r_boq.status_code == 200
    boq = r_boq.json()
    assert boq["available"] is True
    assert boq["item_count"] == 2
    assert len(boq["outliers"]) >= 1
    assert any("104.44%" in f for f in boq["findings"])
    assert len(boq["vendor_correlations"]) == 1

    r_lc = client.patch(
        f"/api/v1/tenders/{t.id}/lifecycle",
        headers=auth_headers,
        json={"award_amount": 5000000, "final_cost": 7200000, "amendment_count": 3, "delay_days": 45, "completion_status": "completed"},
    )
    assert r_lc.status_code == 200
    lc = r_lc.json()
    assert lc["cost_overrun_pct"] == 44.0
    assert lc["additional_expenditure"] == 2200000.0
    assert len(lc["stages"]) == 5


def test_feature7_advanced_evaluation_lab(client: TestClient, auth_headers: dict[str, str]):
    r_lab = client.get("/api/v1/score/evaluation-lab?refresh=true", headers=auth_headers)
    assert r_lab.status_code == 200, r_lab.text
    lab = r_lab.json()
    assert lab["total_scenarios"] == 300
    assert lab["overall_pass_rate"] >= 0.90
    assert lab["evaluation_provenance"] == "synthetic_controlled_seed_stress_test"
    assert len(lab["categories"]) == 10


def test_page_integrations_health_vendors_review_comparative_reports(client: TestClient, db_session, auth_headers: dict[str, str]):
    from app.models.vendor import Vendor
    from app.models.tender import Tender, TenderCategory, TenderStatus
    from app.models.bid import Bid
    from app.models.risk_assessment import RiskAssessment, RiskCategory

    r_hm = client.get("/api/v1/health/models")
    assert r_hm.status_code == 200
    hm = r_hm.json()
    assert "xgboost_loaded" in hm and "nlp_service_ready" in hm

    v1 = Vendor(name="Verified Owner Co", registration_number="REG-VO1", directors='["Director A"]', address="10 Main Rd")
    v2 = Vendor(name="Opaque Shell Co", registration_number="REG-OS2")
    db_session.add_all([v1, v2])
    db_session.flush()

    t1 = Tender(title="Highway Bridge Rehabilitation", department="PWD", category=TenderCategory.INFRASTRUCTURE, estimated_value=4000000, currency="USD", status=TenderStatus.AWARDED, risk_score=0.82)
    t2 = Tender(title="Highway Bridge Resurfacing", department="PWD", category=TenderCategory.INFRASTRUCTURE, estimated_value=4100000, currency="USD", status=TenderStatus.AWARDED, risk_score=0.61)
    db_session.add_all([t1, t2])
    db_session.flush()

    db_session.add_all([
        Bid(tender_id=t1.id, vendor_id=v1.id, bid_amount=3900000, is_winner=True),
        Bid(tender_id=t1.id, vendor_id=v2.id, bid_amount=4050000, is_winner=False),
        Bid(tender_id=t2.id, vendor_id=v1.id, bid_amount=4020000, is_winner=True),
        RiskAssessment(tender_id=t1.id, risk_score=0.82, risk_category=RiskCategory.CRITICAL, model_version="v3", review_status="FLAGGED_FOR_AUDIT"),
        RiskAssessment(tender_id=t2.id, risk_score=0.61, risk_category=RiskCategory.HIGH, model_version="v3", review_status="UNDER_INVESTIGATION"),
    ])
    db_session.commit()

    r_v = client.get("/api/v1/vendors", headers=auth_headers)
    assert r_v.status_code == 200
    v_map = {item["id"]: item for item in r_v.json()}
    assert v_map[v1.id]["ownership_status"] == "verified_independent"
    assert v_map[v2.id]["ownership_status"] == "unverified"
    assert v_map[v1.id]["risk_rank"] == 1

    r_q = client.get("/api/v1/review/queue", headers=auth_headers)
    assert r_q.status_code == 200
    q_items = r_q.json()
    assert len(q_items) >= 2
    assert q_items[0]["due_date"] is not None
    assert "days_remaining" in q_items[0] and "is_overdue" in q_items[0]

    r_rep = client.get(f"/api/v1/reports/comparative?tender_ids={t1.id},{t2.id}", headers=auth_headers)
    assert r_rep.status_code == 200
    rep = r_rep.json()
    assert rep["tender_count"] == 2
    assert "Verified Owner Co" in rep["overlapping_vendors"]
    assert rep["tenders"][0]["source_references"]["tender_record"] == f"tenders.id={t1.id}"

    r_map = client.get("/api/v1/analytics/risk-heatmap?months=6&category=infrastructure&status=awarded", headers=auth_headers)
    assert r_map.status_code == 200
    assert "cells" in r_map.json()
