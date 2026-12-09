"""
PostgreSQL + Actual Alembic Migrations Integration Test — TenderGuard AI.

Verifies schema migrations (`alembic upgrade head`), native PostgreSQL enums
(`riskcategory` including `insufficient_data`), composite indexes, multi-sheet
ingest, ownership-aware `vendor_relation` availability, and rollback/cleanup
directly against PostgreSQL when `DATABASE_URL` points to PostgreSQL.
"""
from __future__ import annotations

import io
import os
import subprocess

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import create_access_token
from app.main import app as fastapi_app


def _is_postgres_available() -> bool:
    url = os.getenv("DATABASE_URL") or settings.DATABASE_URL
    if not url.startswith("postgresql"):
        return False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _is_postgres_available(), reason="Live PostgreSQL instance not reachable")
def test_postgres_migrations_ingest_ownership_availability_and_rollback():
    # 1. Verify actual Alembic migrations run cleanly up to head
    proc = subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=os.path.dirname(os.path.dirname(__file__)),
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.returncode == 0

    cur = subprocess.run(
        ["alembic", "current"],
        cwd=os.path.dirname(os.path.dirname(__file__)),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "(head)" in cur.stdout

    # 2. Verify Postgres enum & composite indexes exist
    db = SessionLocal()
    try:
        enum_rows = db.execute(
            text("SELECT enumlabel FROM pg_enum e JOIN pg_type t ON e.enumtypid = t.oid WHERE t.typname = 'riskcategory'")
        ).fetchall()
        enum_vals = {r[0] for r in enum_rows}
        assert "insufficient_data" in enum_vals

        idx_rows = db.execute(
            text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
        ).fetchall()
        idx_names = {r[0] for r in idx_rows}
        assert "ix_bids_tender_vendor" in idx_names
        assert "ix_ra_tender_id_desc" in idx_names
    finally:
        db.close()

    # 3. Real multi-sheet upload into PostgreSQL + scoring + rollback cleanup
    wb = Workbook()
    ws_t = wb.active
    ws_t.title = "Tenders"
    ws_t.append(["tender_id", "title", "department", "estimated_value", "published_date", "deadline", "category", "status"])
    ws_t.append(["PG-TEST-T1", "Postgres Verification Bridge", "PG Test Dept", 500000, "2025-02-01", "2025-03-01", "construction", "awarded"])

    ws_v = wb.create_sheet("Vendors")
    ws_v.append(["name", "registration_number"])
    # Intentionally omit directors & address so ownership metadata is missing!
    ws_v.append(["PG Vendor Alpha NoOwnership", "PG-REG-001"])
    ws_v.append(["PG Vendor Beta NoOwnership", "PG-REG-002"])

    ws_b = wb.create_sheet("Bids")
    ws_b.append(["tender_id", "vendor_id", "bid_amount", "is_winner"])
    ws_b.append(["PG-TEST-T1", "PG-REG-001", 495000, "true"])
    ws_b.append(["PG-TEST-T1", "PG-REG-002", 510000, "false"])

    buf = io.BytesIO()
    wb.save(buf)

    fastapi_app.dependency_overrides.clear()
    token = create_access_token({"sub": "pgtest@tenderguard.gov", "name": "PG Tester", "role": "admin"})
    headers = {"Authorization": f"Bearer {token}"}

    batch_id = None
    with TestClient(fastapi_app) as client:
        r_up = client.post(
            "/api/v1/ingest/excel?sheet=multi_sheet",
            headers=headers,
            files={"file": ("pg_test_no_ownership.xlsx", io.BytesIO(buf.getvalue()), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert r_up.status_code == 200, r_up.text
        up_json = r_up.json()
        batch_id = up_json["batch_id"]
        assert up_json["accepted_tenders"] == 1
        assert up_json["accepted_vendors"] == 2
        assert up_json["accepted_bids"] == 2

        try:
            from app.models import Tender
            db_q = SessionLocal()
            try:
                t_row = db_q.query(Tender).filter(Tender.title == "Postgres Verification Bridge").order_by(Tender.id.desc()).first()
                assert t_row is not None
                t_id = t_row.id
            finally:
                db_q.close()
            r_sc = client.post(f"/api/v1/score/{t_id}", headers=headers)
            assert r_sc.status_code == 200, r_sc.text
            expl = r_sc.json()["explanation_json"]
            # Because vendors have NO ownership/director/address data, vendor_relation must be unavailable (None), NOT 0.0!
            assert expl["detector_availability"]["vendor_relation"]["available"] is False
            assert expl["detector_availability"]["vendor_relation"]["ownership_verified"] is False
            assert expl["sub_scores"]["vendor_relation"] is None
        finally:
            if batch_id:
                r_rb = client.post(f"/api/v1/ingest/jobs/{batch_id}/rollback", headers=headers)
                assert r_rb.status_code == 200
