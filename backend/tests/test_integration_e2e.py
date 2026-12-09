"""
End-to-End Integration Tests:
  - Scoring + Insufficient Data + SHAP Local + Counterfactual Scale
  - Investigation Queue Workflow (priority, assignee, evidence, dismissal, history)
  - Forensic PDF Dossier Generation
  - Tamper-Evident Audit Hash Chain (verify -> tamper -> detect -> repair)
  - Graph Analytics (bipartite, Jaccard, observed vs inferred, BFS/DFS explore)
"""
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.bid import Bid
from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.vendor_relationship import RelationshipType, VendorRelationship


def test_e2e_scoring_investigation_report_and_graph(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    # 1. Create vendors + relationship + tender + 3 bids
    v1 = Vendor(name="E2E Alpha Corp", registration_number="REG-E2E-1", source="user_upload")
    v2 = Vendor(name="E2E Beta Corp", registration_number="REG-E2E-2", source="user_upload")
    v3 = Vendor(name="E2E Gamma Corp", registration_number="REG-E2E-3", source="user_upload")
    db_session.add_all([v1, v2, v3])
    db_session.flush()

    db_session.add(VendorRelationship(
        vendor_a_id=v1.id, vendor_b_id=v2.id,
        relationship_type=RelationshipType.SHARED_DIRECTOR,
        confidence_score=0.95, source="user_upload",
    ))

    t = Tender(
        title="E2E Highway Corridor Contract",
        department="Ministry of Transport",
        estimated_value=10_000_000,
        category="construction",
        description="Highway expansion and bridge works.",
        status="awarded",
        source="user_upload",
    )
    db_session.add(t)
    db_session.flush()

    db_session.add_all([
        Bid(tender_id=t.id, vendor_id=v1.id, bid_amount=9_800_000, is_winner=True, source="user_upload"),
        Bid(tender_id=t.id, vendor_id=v2.id, bid_amount=9_920_000, is_winner=False, source="user_upload"),
        Bid(tender_id=t.id, vendor_id=v3.id, bid_amount=11_400_000, is_winner=False, source="user_upload"),
    ])
    db_session.commit()

    # 2. Score tender & inspect risk + TreeSHAP + counterfactual
    r_score = client.post(f"/api/v1/score/{t.id}", headers=auth_headers)
    assert r_score.status_code == 200, r_score.text
    ra = r_score.json()
    assert ra["data_completeness"]["insufficient_data"] is False
    assert "shap_local" in ra["explanation_json"]
    assert "detector_availability" in ra["explanation_json"]

    r_cf = client.get(f"/api/v1/tenders/{t.id}/counterfactual", headers=auth_headers)
    assert r_cf.status_code == 200
    cf_data = r_cf.json()
    assert cf_data["current_score"] == round(ra["risk_score"] * 100.0, 2)

    # 3. Investigation workflow update + queue verification
    r_rev = client.patch(
        f"/api/v1/tenders/{t.id}/review",
        headers=auth_headers,
        json={
            "review_status": "UNDER_INVESTIGATION",
            "priority": "high",
            "assigned_to": "Senior Investigator",
            "case_notes": "Reviewing shared director disclosure.",
            "evidence_links": ["https://registry.example/doc-1"],
            "decision_rationale": "Shared director + tight cover spread.",
        },
    )
    assert r_rev.status_code == 200, r_rev.text
    assert len(r_rev.json()["decision_history"]) == 1

    r_queue = client.get("/api/v1/review/queue", headers=auth_headers)
    assert r_queue.status_code == 200
    assert any(item["tender_id"] == t.id and item["priority"] == "high" for item in r_queue.json())

    # 4. Generate Forensic PDF Dossier
    r_pdf = client.get(f"/api/v1/reports/tender/{t.id}/pdf", headers=auth_headers)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF-")

    # 5. Graph analytics + BFS/DFS exploration
    r_graph = client.get("/api/v1/collusion/graph", headers=auth_headers)
    assert r_graph.status_code == 200
    g = r_graph.json()
    assert g["bipartite_stats"]["observed_edges"] >= 1
    assert any(lnk["evidence_source"] == "observed" and "jaccard_similarity" in lnk for lnk in g["links"])

    r_bfs = client.get(f"/api/v1/collusion/explore?start_vendor_id={v1.id}&mode=bfs&max_depth=2", headers=auth_headers)
    assert r_bfs.status_code == 200
    assert len(r_bfs.json()["traversal_order"]) >= 2

    r_dfs = client.get(f"/api/v1/collusion/explore?start_vendor_id={v1.id}&mode=dfs&max_depth=2", headers=auth_headers)
    assert r_dfs.status_code == 200
    assert len(r_dfs.json()["traversal_order"]) >= 2


def test_insufficient_data_single_bid_tender(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    v = Vendor(name="Solo Vendor", registration_number="REG-SOLO-1", source="user_upload")
    t = Tender(title="Single Bid Tender", department="Dept X", status="open", source="user_upload")
    db_session.add_all([v, t])
    db_session.flush()
    db_session.add(Bid(tender_id=t.id, vendor_id=v.id, bid_amount=100_000, is_winner=True, source="user_upload"))
    db_session.commit()

    r = client.post(f"/api/v1/score/{t.id}", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["data_completeness"]["insufficient_data"] is True
    assert data["risk_category"] == "insufficient_data"
    assert data["explanation_json"]["risk_category"] == "insufficient_data"
    assert data["explanation_json"]["risk_dimensions"]["final_risk"]["reliable"] is False
    assert data["explanation_json"]["risk_dimensions"]["final_risk"]["score"] is None
    # Unavailable detectors return None instead of 0.0
    assert data["explanation_json"]["sub_scores"]["bid_rotation"] is None
    assert data["explanation_json"]["detector_availability"]["bid_rotation"]["status"] == "unavailable"


def test_strong_relational_evidence_not_suppressed_and_alerts_emitted():
    from app.core.risk_policy import (
        compute_hybrid_risk_score,
        compute_weighted_detector_score,
        generate_investigation_alerts,
    )

    sub_scores = {
        "price_anomaly": 10.0,
        "repeated_winner": 12.0,
        "vendor_relation": 90.0,
        "bid_rotation": None,
        "cover_bidding": 70.0,
        "complementary_bidding": 20.0,
        "collusion_emergence": 75.0,
    }
    availability = {
        k: {"available": v is not None, "status": "available" if v is not None else "unavailable"}
        for k, v in sub_scores.items()
    }
    rel_feats = {
        "co_bidding_frequency": 0.80,
        "jaccard_similarity": 0.75,
        "community_density": 0.80,
        "vendor_relationship_evidence": 0.90,
    }

    hybrid_score, method = compute_hybrid_risk_score(
        ml_model_score=8.0,
        relational_signal_score=90.0,
        sub_scores=sub_scores,
        relational_features=rel_feats,
    )
    assert hybrid_score >= 70.0
    assert method == "hybrid_ml_plus_strong_relational_override"

    alerts = generate_investigation_alerts(sub_scores, availability, rel_feats, insufficient_data=False)
    alert_ids = {a["alert_id"] for a in alerts}
    assert "DIRECT_CORPORATE_LINK" in alert_ids
    assert "HIGH_CO_BIDDING_CARTEL" in alert_ids

    w_score, norm_w = compute_weighted_detector_score(sub_scores, availability)
    assert w_score is not None
    assert norm_w["bid_rotation"] == 0.0
    assert abs(sum(norm_w.values()) - 1.0) < 1e-2


def test_intelligence_hhi_vendor_profile_and_tfidf_similarity(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    v1 = Vendor(name="Alpha Infra", registration_number="REG-INT-1", source="user_upload")
    v2 = Vendor(name="Beta Infra", registration_number="REG-INT-2", source="user_upload")
    t1 = Tender(
        title="Highway Bridge Rehabilitation Phase One",
        department="Roads Authority",
        category="construction",
        estimated_value=2_000_000,
        description="Rehabilitation of reinforced concrete bridge deck and expansion joints.",
        status="awarded",
        risk_score=0.80,
        source="user_upload",
    )
    t2 = Tender(
        title="Highway Bridge Rehabilitation Phase Two",
        department="Roads Authority",
        category="construction",
        estimated_value=2_100_000,
        description="Rehabilitation of reinforced concrete bridge deck and expansion joints.",
        status="awarded",
        risk_score=0.30,
        source="user_upload",
    )
    db_session.add_all([v1, v2, t1, t2])
    db_session.flush()
    db_session.add_all([
        Bid(tender_id=t1.id, vendor_id=v1.id, bid_amount=1_950_000, is_winner=True, source="user_upload"),
        Bid(tender_id=t1.id, vendor_id=v2.id, bid_amount=2_050_000, is_winner=False, source="user_upload"),
        Bid(tender_id=t2.id, vendor_id=v1.id, bid_amount=2_000_000, is_winner=True, source="user_upload"),
        Bid(tender_id=t2.id, vendor_id=v2.id, bid_amount=2_150_000, is_winner=False, source="user_upload"),
    ])
    db_session.commit()

    r_ven = client.get(f"/api/v1/vendors/{v1.id}", headers=auth_headers)
    assert r_ven.status_code == 200
    v_data = r_ven.json()
    assert v_data["department_concentration"]["hhi"] == 1.0
    assert v_data["department_concentration"]["top_department"] == "Roads Authority"
    assert v_data["total_awarded_value"] == 3_950_000.0

    r_hhi = client.get("/api/v1/analytics/market-concentration", headers=auth_headers)
    assert r_hhi.status_code == 200
    assert any(seg["department"] == "Roads Authority" and seg["hhi"] == 10000.0 for seg in r_hhi.json())

    r_sum = client.get("/api/v1/analytics/summary", headers=auth_headers)
    assert r_sum.status_code == 200
    assert r_sum.json()["flagged_contract_value"] >= 2_000_000.0
    assert "not confirmed fraud loss" in r_sum.json()["flagged_value_note"].lower()

    r_sim = client.get(f"/api/v1/tenders/{t1.id}/document-similarity", headers=auth_headers)
    assert r_sim.status_code == 200
    sim_data = r_sim.json()
    assert sim_data["near_duplicates_count"] >= 1
    assert sim_data["matches"][0]["tender_id"] == t2.id
    assert sim_data["matches"][0]["is_near_duplicate"] is True


def test_vendor_relation_ownership_verified_vs_missing_ownership(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    from datetime import date

    # Case A: 4 vendors with NO ownership/director/address data -> unavailable (None), NOT 0.0
    v_no = [Vendor(name=f"NoOwn-{i}", registration_number=f"REG-NO-{i}", source="user_upload") for i in range(4)]
    t_no = Tender(
        title="Missing Ownership Tender", department="Dept M", estimated_value=400_000,
        description="Spec", published_date=date(2025, 1, 10), deadline=date(2025, 2, 10),
        status="awarded", source="user_upload",
    )
    db_session.add_all(v_no + [t_no])
    db_session.flush()
    for idx, v in enumerate(v_no):
        db_session.add(Bid(tender_id=t_no.id, vendor_id=v.id, bid_amount=390_000 + idx * 15_000, is_winner=(idx == 0), source="user_upload"))

    # Case B: 4 vendors WITH verified independent directors & addresses -> available=True, sub_score=0.0
    v_ok = [
        Vendor(
            name=f"Verified-{i}", registration_number=f"REG-OK-{i}",
            directors=f'["Director {i}"]', address=f"{i * 10} Independent Ave", source="user_upload",
        )
        for i in range(4)
    ]
    t_ok = Tender(
        title="Verified Independent Ownership Tender", department="Dept M", estimated_value=400_000,
        description="Spec", published_date=date(2025, 1, 10), deadline=date(2025, 2, 10),
        status="awarded", source="user_upload",
    )
    db_session.add_all(v_ok + [t_ok])
    db_session.flush()
    for idx, v in enumerate(v_ok):
        db_session.add(Bid(tender_id=t_ok.id, vendor_id=v.id, bid_amount=390_000 + idx * 15_000, is_winner=(idx == 0), source="user_upload"))
    db_session.commit()

    r_no = client.post(f"/api/v1/score/{t_no.id}", headers=auth_headers).json()["explanation_json"]
    assert r_no["detector_availability"]["vendor_relation"]["available"] is False
    assert r_no["detector_availability"]["vendor_relation"]["ownership_verified"] is False
    assert r_no["sub_scores"]["vendor_relation"] is None

    r_ok = client.post(f"/api/v1/score/{t_ok.id}", headers=auth_headers).json()["explanation_json"]
    assert r_ok["detector_availability"]["vendor_relation"]["available"] is True
    assert r_ok["detector_availability"]["vendor_relation"]["ownership_verified"] is True
    assert r_ok["sub_scores"]["vendor_relation"] == 0.0


def test_audit_chain_verify_tamper_detection_and_repair(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
    monkeypatch,
):
    from app.core.config import settings

    # By default (DEMO_MODE=False), destructive tamper/repair endpoints must be forbidden (403)
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.post("/api/v1/audit/simulate-tamper", headers=auth_headers, json={}).status_code == 403
    assert client.post("/api/v1/audit/repair", headers=auth_headers).status_code == 403

    # Even if DEMO_MODE=True, production environment must block destructive audit ops
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert client.post("/api/v1/audit/simulate-tamper", headers=auth_headers, json={}).status_code == 403

    # In isolated non-production demo mode, tamper + repair works and preserves evidence
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    r_ledger = client.get("/api/v1/audit/ledger", headers=auth_headers)
    assert r_ledger.status_code == 200
    assert r_ledger.json()["is_valid"] is True

    r_tamper = client.post("/api/v1/audit/simulate-tamper", headers=auth_headers, json={})
    assert r_tamper.status_code == 200
    r_ver = client.post("/api/v1/audit/verify", headers=auth_headers)
    assert r_ver.status_code == 200
    assert r_ver.json()["is_valid"] is False

    r_rep = client.post("/api/v1/audit/repair", headers=auth_headers)
    assert r_rep.status_code == 200
    assert r_rep.json()["preserved_tampered_count"] >= 1
    assert client.post("/api/v1/audit/verify", headers=auth_headers).json()["is_valid"] is True

    head = db_session.query(AuditLog).order_by(AuditLog.id.desc()).first()
    head.detail = "SILENTLY_ALTERED_DETAIL"
    db_session.commit()
    r_silent = client.post("/api/v1/audit/verify", headers=auth_headers)
    assert r_silent.json()["is_valid"] is False
