"""
Forensic PDF Report Generation Endpoints.
"""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.services import reports as reports_svc

router = APIRouter()


@router.get("/tender/{tender_id}/pdf")
def download_tender_pdf_report(
    tender_id: int,
    investigator: str = Query("Chief Procurement Auditor"),
    db: Session = Depends(get_db),
):
    """
    Generates and streams an official, tamper-evident statutory PDF audit dossier.
    """
    try:
        pdf_bytes = reports_svc.generate_tender_pdf_report(
            tender_id=tender_id, db=db, investigator=investigator
        )
        filename = f"TenderGuard_Audit_Dossier_TND_{tender_id:05d}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "X-Audit-Dossier-Tender-ID": str(tender_id),
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate audit report: {e}")
