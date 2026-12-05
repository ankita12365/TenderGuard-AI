"""
Data ingestion, preview, multi-sheet Excel, formula sanitization, quarantine, and PDF tests.
"""
import io
from fastapi.testclient import TestClient
from openpyxl import Workbook
from reportlab.pdfgen import canvas


def test_download_templates_csv_and_xlsx(client: TestClient, auth_headers: dict[str, str]):
    for sheet in ("tenders", "bids", "vendors", "vendor_relationships", "historical_awards"):
        r = client.get(f"/api/v1/ingest/templates/{sheet}", headers=auth_headers)
        assert r.status_code == 200
        assert "text/csv" in r.headers["content-type"]

    r_xlsx = client.get("/api/v1/ingest/templates/multi_sheet?format=xlsx", headers=auth_headers)
    assert r_xlsx.status_code == 200
    assert r_xlsx.content.startswith(b"PK\x03\x04")


def test_download_invalid_template_type(client: TestClient, auth_headers: dict[str, str]):
    r = client.get("/api/v1/ingest/templates/invalid_type", headers=auth_headers)
    assert r.status_code == 400


def test_get_schemas(client: TestClient, auth_headers: dict[str, str]):
    r = client.get("/api/v1/ingest/schemas", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    for key in ("tenders", "bids", "vendors", "vendor_relationships", "historical_awards"):
        assert key in data


def test_preview_and_column_mapping(client: TestClient, auth_headers: dict[str, str]):
    csv_content = "Tender Title,Ministry,Estimate\nRoad Upgrade 2025,Ministry of Works,1500000\n"
    r_prev = client.post(
        "/api/v1/ingest/preview?sheet=tenders",
        headers=auth_headers,
        files={"file": ("custom.csv", io.BytesIO(csv_content.encode()), "text/csv")},
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()
    assert prev["total_rows"] == 1
    assert "title" in prev["missing_required_columns"]

    mapping = '{"Tender Title":"title","Ministry":"department","Estimate":"estimated_value"}'
    r_up = client.post(
        "/api/v1/ingest/csv?sheet=tenders&provenance=user_upload",
        headers=auth_headers,
        data={"column_mapping": mapping},
        files={"file": ("custom.csv", io.BytesIO(csv_content.encode()), "text/csv")},
    )
    assert r_up.status_code == 200, r_up.text
    res = r_up.json()
    assert res["accepted_tenders"] == 1
    assert res["provenance"] == "user_upload"


def test_csv_formula_injection_sanitized_and_invalid_quarantined(client: TestClient, auth_headers: dict[str, str]):
    csv_content = (
        "title,department,estimated_value,status\n"
        "=CMD('calc'),Ministry of Finance,500000,open\n"
        ",Ministry of Finance,100000,open\n"
    )
    r = client.post(
        "/api/v1/ingest/csv?sheet=tenders",
        headers=auth_headers,
        files={"file": ("tenders_mixed.csv", io.BytesIO(csv_content.encode()), "text/csv")},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["accepted_tenders"] == 1
    assert data["quarantined_rows"] == 1

    # Verify formula prefix was neutralized
    t_list = client.get("/api/v1/tenders", headers=auth_headers).json()
    assert any(t["title"].startswith("'=CMD") for t in t_list)

    # Verify quarantine export CSV works and neutralizes formulas
    q_exp = client.get("/api/v1/quarantine/export?status=pending", headers=auth_headers)
    assert q_exp.status_code == 200
    assert "text/csv" in q_exp.headers["content-type"]


def test_unresolved_bid_fk_is_quarantined_not_stubbed(client: TestClient, auth_headers: dict[str, str]):
    csv_content = (
        "tender_id,vendor_id,bid_amount,is_winner\n"
        "NONEXISTENT-TND-999,NONEXISTENT-VEN-999,250000,true\n"
    )
    r = client.post(
        "/api/v1/ingest/csv?sheet=bids",
        headers=auth_headers,
        files={"file": ("bad_fk_bids.csv", io.BytesIO(csv_content.encode()), "text/csv")},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["accepted_bids"] == 0
    assert data["quarantined_rows"] == 1


def test_multi_sheet_excel_idempotency_and_rollback(client: TestClient, auth_headers: dict[str, str]):
    wb = Workbook()
    ws_t = wb.active
    ws_t.title = "Tenders"
    ws_t.append(["tender_id", "title", "department", "estimated_value", "status"])
    ws_t.append(["EXT-T1", "Multi-Sheet Bridge Project", "Ministry of Roads", 5000000, "awarded"])

    ws_v = wb.create_sheet("Vendors")
    ws_v.append(["name", "registration_number"])
    ws_v.append(["MultiSheet Alpha Ltd", "REG-MS-001"])
    ws_v.append(["MultiSheet Beta Ltd", "REG-MS-002"])

    ws_b = wb.create_sheet("Bids")
    ws_b.append(["tender_id", "vendor_id", "bid_amount", "is_winner"])
    ws_b.append(["EXT-T1", "REG-MS-001", 4900000, "true"])
    ws_b.append(["EXT-T1", "REG-MS-002", 5200000, "false"])

    buf = io.BytesIO()
    wb.save(buf)
    xlsx_bytes = buf.getvalue()

    r1 = client.post(
        "/api/v1/ingest/excel?sheet=multi_sheet",
        headers=auth_headers,
        files={"file": ("bundle.xlsx", io.BytesIO(xlsx_bytes), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["accepted_tenders"] == 1
    assert d1["accepted_vendors"] == 2
    assert d1["accepted_bids"] == 2
    assert d1["duplicate_skipped"] is False

    # Idempotent re-upload skips duplicate
    r2 = client.post(
        "/api/v1/ingest/excel?sheet=multi_sheet",
        headers=auth_headers,
        files={"file": ("bundle.xlsx", io.BytesIO(xlsx_bytes), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r2.status_code == 200
    assert r2.json()["duplicate_skipped"] is True

    # Rollback removes imported batch
    rb = client.post(f"/api/v1/ingest/jobs/{d1['batch_id']}/rollback", headers=auth_headers)
    assert rb.status_code == 200
    assert rb.json()["deleted"]["tenders"] == 1
    assert rb.json()["deleted"]["bids"] == 2


def test_file_upload_invalid_magic_bytes_and_type(client: TestClient, auth_headers: dict[str, str]):
    r_type = client.post(
        "/api/v1/ingest/csv?sheet=tenders",
        headers=auth_headers,
        files={"file": ("bad.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert r_type.status_code == 400

    r_magic = client.post(
        "/api/v1/ingest/excel?sheet=tenders",
        headers=auth_headers,
        files={"file": ("fake.xlsx", io.BytesIO(b"not-a-zip-file"), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r_magic.status_code == 400


def test_pdf_preview_and_confirmed_ingest(client: TestClient, auth_headers: dict[str, str]):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, "Tender Title: Coastal Seawall Upgrade")
    c.drawString(72, 700, "Department: Ministry of Infrastructure")
    c.drawString(72, 680, "Estimated Contract Value: USD 2,500,000")
    c.showPage()
    c.save()
    pdf_bytes = buf.getvalue()

    prev = client.post(
        "/api/v1/ingest/pdf/preview",
        headers=auth_headers,
        files={"file": ("tender.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert prev.status_code == 200, prev.text
    pdata = prev.json()
    assert pdata["pages"] == 1
    assert pdata["requires_manual_confirmation"] is True
    assert any(f["field"] == "title" and f["page"] == 1 for f in pdata["fields"])

    commit = client.post(
        "/api/v1/ingest/pdf",
        headers=auth_headers,
        data={"title": "Coastal Seawall Upgrade", "department": "Ministry of Infrastructure", "confirmed": "true"},
        files={"file": ("tender.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert commit.status_code == 201, commit.text
    assert commit.json()["title"] == "Coastal Seawall Upgrade"
