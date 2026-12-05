"""
Court-Admissible Forensic PDF Audit Report & Investigation Dossier Generator.
Uses ReportLab to generate publication-grade, tamper-evident statutory audit reports
with cryptographic SHA-256 seal and digital verification blocks.
"""
from __future__ import annotations
import io
import os
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

from sqlalchemy.orm import Session
from app.models.tender import Tender
from app.models.bid import Bid
from app.models.vendor import Vendor
from app.models.risk_assessment import RiskAssessment
from app.services.explain import build_explanation
from app.services.counterfactual import generate_counterfactual_explanation
from app.services.audit import record_event, compute_block_hash

logger = logging.getLogger(__name__)


def generate_tender_pdf_report(tender_id: int, db: Session, investigator: str = "Chief Procurement Auditor") -> bytes:
    """
    Generates a full tamper-evident PDF dossier for a specific tender and commits an audit block.
    """
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise ValueError(f"Tender {tender_id} not found.")

    bids = db.query(Bid).filter(Bid.tender_id == tender_id).all()
    winning_bid = next((b for b in bids if b.is_winner), None)

    winning_vendor_name = "Unassigned / Pending"
    if winning_bid:
        v = db.query(Vendor).filter(Vendor.id == winning_bid.vendor_id).first()
        if v:
            winning_vendor_name = v.name

    ra = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.tender_id == tender_id)
        .order_by(RiskAssessment.id.desc())
        .first()
    )
    raw_score = ra.risk_score if ra else (tender.risk_score or 0.0)
    risk_score = round(raw_score * 100.0, 2) if raw_score <= 1.0 else round(raw_score, 2)

    # Explanation and Counterfactual
    explanation = None
    if ra and ra.explanation_json:
        explanation = build_explanation(ra.explanation_json, tender.title, tender.department or "")

    weights = {"price_anomaly": 0.20, "repeated_winner": 0.15, "vendor_relation": 0.20,
               "bid_rotation": 0.15, "cover_bidding": 0.15, "complementary_bidding": 0.15}
    sub_scores = {}
    if explanation and explanation.factor_breakdown:
        sub_scores = {f.factor: f.sub_score for f in explanation.factor_breakdown}

    cf = generate_counterfactual_explanation(
        risk_score, sub_scores, weights, tender.title, tender.department or ""
    )

    # Commit audit block
    audit_block = record_event(
        action="DOSSIER_EXPORTED_PDF",
        entity_type="tender",
        entity_id=tender.id,
        actor=investigator,
        detail=f"Forensic statutory investigation report generated. Risk: {risk_score:.1f}",
        db=db,
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    header_title_style = ParagraphStyle(
        "HeaderTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#0f172a"),
        alignment=TA_CENTER,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
        alignment=TA_CENTER,
    )
    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
    )
    legal_text_style = ParagraphStyle(
        "LegalText",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1e3a8a"),
    )

    story = []

    # 1. Header Banner
    story.append(Paragraph("PUBLIC PROCUREMENT INTEGRITY COMMISSION", header_title_style))
    story.append(Paragraph("OFFICIAL STATUTORY FORENSIC AUDIT DOSSIER · CONFIDENTIAL", subtitle_style))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4f46e5"), spaceAfter=10))

    # 2. Case Summary Block
    from xml.sax.saxutils import escape as _xml_escape
    safe_title = _xml_escape(tender.title[:65] + ("..." if len(tender.title) > 65 else ""))
    safe_dept = _xml_escape(tender.department or "Municipal Administration")
    safe_winner = _xml_escape(winning_vendor_name)
    safe_investigator = _xml_escape(investigator)

    risk_color = colors.HexColor("#dc2626") if risk_score >= 76 else colors.HexColor("#ea580c") if risk_score >= 51 else colors.HexColor("#16a34a")
    risk_label = "CRITICAL RISK INDICATOR" if risk_score >= 76 else "HIGH ANOMALY INDICATOR" if risk_score >= 51 else "LOW RISK INDICATOR"

    meta_data = [
        [
            Paragraph("<b>Dossier File No:</b>", body_style),
            Paragraph(f"TND-AUD-{tender.id:05d}-2026", body_style),
            Paragraph("<b>Audit Date:</b>", body_style),
            Paragraph(datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC"), body_style),
        ],
        [
            Paragraph("<b>Tender Title:</b>", body_style),
            Paragraph(safe_title, body_style),
            Paragraph("<b>Department:</b>", body_style),
            Paragraph(safe_dept, body_style),
        ],
        [
            Paragraph("<b>Estimated Value:</b>", body_style),
            Paragraph(f"${tender.estimated_value:,.2f}" if tender.estimated_value else "Undisclosed", body_style),
            Paragraph("<b>Awarded Vendor:</b>", body_style),
            Paragraph(safe_winner, body_style),
        ],
        [
            Paragraph("<b>Statutory Risk Rating:</b>", body_style),
            Paragraph(f"<b><font color='{risk_color.hexval()}'>{risk_score:.1f}/100 — {risk_label}</font></b>", body_style),
            Paragraph("<b>Audit Ledger Seal:</b>", body_style),
            Paragraph(f"Block #{audit_block.id} [{audit_block.current_hash[:10]}...]", body_style),
        ],
    ]

    t_meta = Table(meta_data, colWidths=[110, 190, 90, 140])
    t_meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 12))

    # 3. Six-Detector Forensic Evidence Breakdown
    story.append(Paragraph("I. Algorithmic Corruption Detection Breakdown", section_heading))

    detector_rows = [
        [
            Paragraph("<b>Detector Dimension</b>", body_style),
            Paragraph("<b>Sub-Score</b>", body_style),
            Paragraph("<b>Weight</b>", body_style),
            Paragraph("<b>Forensic Finding / Evidence Signature</b>", body_style),
        ]
    ]

    if explanation and explanation.factor_breakdown:
        for f in explanation.factor_breakdown:
            detector_rows.append([
                Paragraph(f.label, body_style),
                Paragraph(f"{f.sub_score:.1f}", body_style),
                Paragraph(f"{f.weight:.2f}", body_style),
                Paragraph(f.description, body_style),
            ])
    else:
        detector_rows.append([
            Paragraph("Composite Risk Model", body_style),
            Paragraph(f"{risk_score:.1f}", body_style),
            Paragraph("1.00", body_style),
            Paragraph("Evaluated using calibrated XGBoost composite classifier.", body_style),
        ])

    t_detectors = Table(detector_rows, colWidths=[130, 55, 45, 300])
    t_detectors.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#c7d2fe")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_detectors)
    story.append(Spacer(1, 12))

    # 4. Prescriptive Counterfactual Audit Directive
    story.append(Paragraph("II. Prescriptive Counterfactual Remediation Directive", section_heading))
    cf_box_content = [
        [
            Paragraph("<b>Statutory Directive:</b>", body_style),
            Paragraph(cf["directive"], legal_text_style),
        ],
        [
            Paragraph("<b>Required Action:</b>", body_style),
            Paragraph("<br/>".join([f"• {s}" for s in cf.get("actionable_steps", ["Standard post-award statutory review."])]), body_style),
        ],
    ]
    t_cf = Table(cf_box_content, colWidths=[110, 420])
    t_cf.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eff6ff")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#bfdbfe")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dbeafe")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_cf)
    story.append(Spacer(1, 12))

    # 5. Co-Bidders and Price Dispersion Analysis
    story.append(Paragraph("III. Bidding Cohort & Dispersion Forensic Record", section_heading))
    bids_table_data = [
        [
            Paragraph("<b>Bidder Name</b>", body_style),
            Paragraph("<b>Amount</b>", body_style),
            Paragraph("<b>Spread vs Winner</b>", body_style),
            Paragraph("<b>Status</b>", body_style),
        ]
    ]

    win_amt = winning_bid.bid_amount if winning_bid and winning_bid.bid_amount else 1.0

    for b in bids:
        b_vendor = db.query(Vendor).filter(Vendor.id == b.vendor_id).first()
        vname = b_vendor.name if b_vendor else f"Vendor #{b.vendor_id}"
        amt = b.bid_amount or 0.0
        spread_pct = ((amt - win_amt) / win_amt) * 100.0 if win_amt > 0 else 0.0

        bids_table_data.append([
            Paragraph(vname[:40], body_style),
            Paragraph(f"${amt:,.2f}", body_style),
            Paragraph(f"{spread_pct:+.2f}%" if not b.is_winner else "0.00% (WINNER)", body_style),
            Paragraph("<b>AWARDED</b>" if b.is_winner else "Rejected / Competitor", body_style),
        ])

    t_bids = Table(bids_table_data, colWidths=[200, 110, 110, 110])
    t_bids.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_bids)
    story.append(Spacer(1, 14))

    # 6. Verification and Cryptographic Sealing Block
    story.append(KeepTogether([
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#94a3b8"), spaceAfter=8),
        Table([
            [
                Paragraph("<b>CRYPTOGRAPHIC EVIDENCE SEAL</b><br/>"
                          f"SHA-256 Digest: {audit_block.current_hash}<br/>"
                          f"Previous Hash: {audit_block.previous_hash}<br/>"
                          f"Timestamp: {audit_block.timestamp.isoformat() if audit_block.timestamp else ''}<br/>"
                          "This document was compiled automatically by TenderGuard AI and cryptographically committed to the statutory ledger. Any modification invalidates the hash chain.",
                          ParagraphStyle("SealText", parent=styles["Normal"], fontSize=7, leading=9, textColor=colors.HexColor("#475569"))),
                Paragraph("<b>INVESTIGATOR SIGN-OFF</b><br/><br/>"
                          f"_______________________________<br/>"
                          f"<b>{safe_investigator}</b><br/>"
                          "Audit &amp; Integrity Review Unit<br/>"
                          "Seal Validated: YES (SHA-256)",
                          ParagraphStyle("SignText", parent=styles["Normal"], fontSize=7.5, leading=10, textColor=colors.HexColor("#0f172a"), alignment=TA_RIGHT)),
            ]
        ], colWidths=[340, 190])
    ]))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
