#!/usr/bin/env python
"""
resolve_quarantined_files.py — Reprocess and resolve quarantined tenders and bids.

Reprocesses:
  1. 36 tenders from 'tenders.csv' (resolving category normalization and ref IDs).
  2. 99 bids from 'bids.csv' (resolving vendor_name to Vendor and tender_id reference to Tender).
Marks processed quarantine records as 'resolved'.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure app is importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.quarantine import QuarantineRecord, QuarantineStatus
from app.models.tender import Tender, TenderStatus, TenderCategory
from app.models.vendor import Vendor
from app.models.bid import Bid
from app.services.validators import validate_tender_row, validate_bid_row

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("resolve_quarantine")


def resolve_quarantined_data():
    db: Session = SessionLocal()

    # -----------------------------------------------------------------------
    # 1. Reprocess quarantined tenders from 'tenders.csv'
    # -----------------------------------------------------------------------
    q_tenders = (
        db.query(QuarantineRecord)
        .filter(
            QuarantineRecord.source_file == "tenders.csv",
            QuarantineRecord.entity_type == "tender",
            QuarantineRecord.status == QuarantineStatus.PENDING,
        )
        .order_by(QuarantineRecord.id)
        .all()
    )
    log.info("Found %d pending quarantined records for 'tenders.csv'.", len(q_tenders))

    tenders_created = 0
    tender_ref_map = {}  # "TND-9001" -> Tender.id

    for qr in q_tenders:
        raw_row = json.loads(qr.raw_data)
        t_ref = raw_row.get("tender_id") or raw_row.get("reference_number")

        result = validate_tender_row(raw_row)
        if not result.ok:
            log.warning("Tender %s validation failed: %s (%s)", qr.id, result.reason, result.reason_detail)
            continue

        obj = result.data
        # Check if already in DB
        existing_t = (
            db.query(Tender)
            .filter(
                (Tender.source_document_url == f"ref://{t_ref}")
                | (Tender.title == obj.title)
            )
            .first()
        )
        if not existing_t:
            new_t = Tender(
                title=obj.title,
                department=obj.department,
                estimated_value=obj.estimated_value,
                currency=obj.currency,
                published_date=obj.published_date,
                deadline=obj.deadline,
                category=obj.category,
                description=obj.description,
                source_document_url=f"ref://{t_ref}" if t_ref else obj.source_document_url,
                status=obj.status,
                source="synthetic",
            )
            db.add(new_t)
            db.flush()
            tender_ref_map[t_ref] = new_t.id
            tenders_created += 1
        else:
            tender_ref_map[t_ref] = existing_t.id

        qr.status = QuarantineStatus.RESOLVED
        qr.resolved_at = datetime.now(timezone.utc)

    db.commit()
    log.info("Successfully resolved and ingested %d tenders from 'tenders.csv'.", tenders_created)

    # Refresh tender map for any existing ref:// tenders
    for t_id, t_url in db.execute(text("SELECT id, source_document_url FROM tenders WHERE source_document_url LIKE 'ref://%';")).fetchall():
        ref = t_url.replace("ref://", "").strip()
        tender_ref_map[ref] = t_id

    # -----------------------------------------------------------------------
    # 2. Reprocess quarantined bids from 'bids.csv'
    # -----------------------------------------------------------------------
    q_bids = (
        db.query(QuarantineRecord)
        .filter(
            QuarantineRecord.source_file == "bids.csv",
            QuarantineRecord.entity_type == "bid",
            QuarantineRecord.status == QuarantineStatus.PENDING,
        )
        .order_by(QuarantineRecord.id)
        .all()
    )
    log.info("Found %d pending quarantined records for 'bids.csv'.", len(q_bids))

    bids_created = 0
    seen_bid_keys = set()

    for qr in q_bids:
        raw_row = json.loads(qr.raw_data)
        row = dict(raw_row)

        # Resolve vendor
        v_name = row.get("vendor_name") or row.get("supplier_name") or row.get("vendor")
        if v_name:
            v_name_clean = v_name.strip()
            v_obj = db.query(Vendor).filter(func.lower(Vendor.name) == v_name_clean.lower()).first()
            if not v_obj:
                h = hashlib.sha256(v_name_clean.upper().encode()).hexdigest()[:8].upper()
                v_obj = Vendor(
                    name=v_name_clean,
                    registration_number=f"VEN-SYN-{h}",
                    source="synthetic",
                )
                db.add(v_obj)
                db.flush()
            row["vendor_id"] = v_obj.id

        # Resolve tender
        t_ref = str(row.get("tender_id", "")).strip()
        if t_ref in tender_ref_map:
            row["tender_id"] = tender_ref_map[t_ref]
        else:
            # Look up in DB
            matched_t = db.query(Tender).filter(
                (Tender.source_document_url == f"ref://{t_ref}")
                | (Tender.source_document_url.ilike(f"%{t_ref}%"))
                | (Tender.title.ilike(f"%{t_ref}%"))
            ).first()
            if matched_t:
                row["tender_id"] = matched_t.id
                tender_ref_map[t_ref] = matched_t.id
            else:
                log.warning("Could not resolve tender reference: %s for bid %s", t_ref, qr.id)
                continue

        # Validate
        result = validate_bid_row(row, seen_bid_keys)
        if not result.ok:
            log.warning("Bid %s validation failed: %s (%s)", qr.id, result.reason, result.reason_detail)
            continue

        obj = result.data
        new_b = Bid(
            tender_id=obj.tender_id,
            vendor_id=obj.vendor_id,
            bid_amount=obj.bid_amount,
            submission_date=obj.submission_date,
            is_winner=obj.is_winner,
            technical_score=obj.technical_score or 75.0,
            financial_score=obj.financial_score or 80.0,
            source="synthetic",
        )
        db.add(new_b)
        db.flush()
        bids_created += 1

        qr.status = QuarantineStatus.RESOLVED
        qr.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.close()
    log.info("Successfully resolved and ingested %d bids from 'bids.csv'.", bids_created)


if __name__ == "__main__":
    resolve_quarantined_data()
