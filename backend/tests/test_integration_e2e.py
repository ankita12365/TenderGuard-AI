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
    assert data["explanation_json"]["risk_category"] == "insufficient_data"


def test_audit_chain_verify_tamper_detection_and_repair(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
):
    r_ledger = client.get("/api/v1/audit/ledger", headers=auth_headers)
    assert r_ledger.status_code == 200
    assert r_ledger.json()["is_valid"] is True

    # Simulate tampering via endpoint (changes detail & corrupts current_hash)
    r_tamper = client.post("/api/v1/audit/simulate-tamper", headers=auth_headers, json={})
    assert r_tamper.status_code == 200
    r_ver = client.post("/api/v1/audit/verify", headers=auth_headers)
    assert r_ver.status_code == 200
    assert r_ver.json()["is_valid"] is False

    # Also verify that modifying detail alone WITHOUT clearing current_hash is caught!
    r_rep = client.post("/api/v1/audit/repair", headers=auth_headers)
    assert r_rep.status_code == 200
    assert client.post("/api/v1/audit/verify", headers=auth_headers).json()["is_valid"] is True

    head = db_session.query(AuditLog).order_by(AuditLog.id.desc()).first()
    head.detail = "SILENTLY_ALTERED_DETAIL"
    db_session.commit()
    r_silent = client.post("/api/v1/audit/verify", headers=auth_headers)
    assert r_silent.json()["is_valid"] is False
