"""
Forensic PDF Report Generation Endpoints.
Authenticated users can generate and download tamper-evident PDF dossiers;
investigator identity is derived from the verified JWT token.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenPayload, get_current_user
from app.services import reports as reports_svc

router = APIRouter()


@router.get("/tender/{tender_id}/pdf")
def download_tender_pdf_report(
    tender_id: int,
    db: Session = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Generate and stream a statutory PDF audit dossier."""
    try:
        actor_label = f"{current_user.name} ({current_user.sub})"
        pdf_bytes = reports_svc.generate_tender_pdf_report(
            tender_id=tender_id, db=db, investigator=actor_label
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
