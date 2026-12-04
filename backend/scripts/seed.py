#!/usr/bin/env python
"""
Seed script — generates realistic synthetic data for TenderGuard AI.

Targets:
  - 100 vendors  (~10 "collusion clusters" of 2-4 vendors sharing directors
                   and/or addresses to simulate real-world patterns)
  - 500 tenders  (spread across categories and departments)
  - ~3-8 bids per tender (total ~2 000 bids)
  - VendorRelationship rows for every overlapping pair
  - A stub RiskAssessment for every tender

Usage (inside the backend container or with DB reachable):
    python scripts/seed.py [--drop]

    --drop  : truncate all seeded tables first (safe for dev; irreversible)

The script is idempotent if --drop is not passed; it will skip vendors whose
registration_number already exists and tenders whose title already exists.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

# ── make sure the /app package is importable when run from repo root ──────────
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from faker import Faker
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.tender import Tender, TenderStatus, TenderCategory
from app.models.vendor import Vendor
from app.models.bid import Bid
from app.models.vendor_relationship import VendorRelationship, RelationshipType
from app.models.risk_assessment import RiskAssessment, RiskCategory

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger("seed")

fake = Faker()
Faker.seed(42)
random.seed(42)

# ── Constants ─────────────────────────────────────────────────────────────────
NUM_VENDORS         = 100
NUM_TENDERS         = 500
COLLUSION_CLUSTERS  = 10          # ~10% of vendors deliberately overlapping
CLUSTER_SIZE_RANGE  = (2, 4)      # 2-4 vendors per cluster
BIDS_PER_TENDER_MIN = 2
BIDS_PER_TENDER_MAX = 8
SEED_DATE_START     = date(2020, 1, 1)
SEED_DATE_END       = date(2025, 12, 31)

DEPARTMENTS = [
    "Ministry of Finance", "Ministry of Health", "Ministry of Education",
    "Ministry of Infrastructure", "Department of Defence",
    "Department of Public Works", "Office of the Auditor General",
    "National Roads Authority", "Municipal Services Board",
    "Department of Information Technology", "Department of Agriculture",
    "National Water Authority", "Department of Energy",
]

CATEGORIES = list(TenderCategory)

RISK_DESCRIPTIONS = {
    RiskCategory.LOW:      "Standard procurement — no significant anomalies detected.",
    RiskCategory.MEDIUM:   "Minor irregularities noted; recommend secondary review.",
    RiskCategory.HIGH:     "Multiple red flags present — escalate for investigation.",
    RiskCategory.CRITICAL: "Severe anomalies; potential collusion or fraud indicators.",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def random_date(start: date = SEED_DATE_START, end: date = SEED_DATE_END) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def random_datetime(start: date = SEED_DATE_START, end: date = SEED_DATE_END) -> datetime:
    d = random_date(start, end)
    return datetime(d.year, d.month, d.day,
                    random.randint(0, 23), random.randint(0, 59),
                    tzinfo=timezone.utc)


def random_amount(lo: float = 10_000, hi: float = 50_000_000) -> float:
    return round(random.uniform(lo, hi), 2)


def score_to_category(score: float) -> str:
    if score >= 0.75:
        return RiskCategory.CRITICAL.value
    if score >= 0.50:
        return RiskCategory.HIGH.value
    if score >= 0.25:
        return RiskCategory.MEDIUM.value
    return RiskCategory.LOW.value


# ---------------------------------------------------------------------------
# Vendor generation
# ---------------------------------------------------------------------------

def _make_directors(n: int = 2) -> list[str]:
    return [fake.name() for _ in range(n)]


def build_vendors() -> list[dict]:
    """
    Build 100 vendor dicts.  The first COLLUSION_CLUSTERS * avg_size vendors
    are organised into clusters that share directors and/or addresses.
    """
    vendors: list[dict] = []
    used_reg: set[str] = set()

    def _unique_reg() -> str:
        while True:
            r = f"REG-{fake.bothify('??####??').upper()}"
            if r not in used_reg:
                used_reg.add(r)
                return r

    # ── Collusion clusters ────────────────────────────────────────────────
    cluster_vendor_ids: list[list[int]] = []   # will hold final vendor list indices

    for _ in range(COLLUSION_CLUSTERS):
        size           = random.randint(*CLUSTER_SIZE_RANGE)
        shared_directors = _make_directors(random.randint(1, 3))
        shared_address = fake.address().replace("\n", ", ")
        cluster_indices: list[int] = []

        for _ in range(size):
            # Mix own directors with shared ones
            own_directors = _make_directors(random.randint(0, 2))
            directors = list({*shared_directors, *own_directors})

            vendor = {
                "name":                fake.company(),
                "registration_number": _unique_reg(),
                "address":             shared_address,   # same address = red flag
                "incorporation_date":  random_date(date(2000, 1, 1), date(2020, 12, 31)),
                "directors":           directors,
                "contact_email":       fake.company_email(),
                "_shared_directors":   shared_directors,  # used for relationship generation
                "_cluster_id":         len(cluster_vendor_ids),
            }
            cluster_indices.append(len(vendors))
            vendors.append(vendor)

        cluster_vendor_ids.append(cluster_indices)

    # ── Normal vendors ─────────────────────────────────────────────────────
    while len(vendors) < NUM_VENDORS:
        vendors.append({
            "name":                fake.company(),
            "registration_number": _unique_reg(),
            "address":             fake.address().replace("\n", ", "),
            "incorporation_date":  random_date(date(2000, 1, 1), date(2020, 12, 31)),
            "directors":           _make_directors(random.randint(2, 5)),
            "contact_email":       fake.company_email(),
        })

    return vendors, cluster_vendor_ids


# ---------------------------------------------------------------------------
# Tender generation
# ---------------------------------------------------------------------------

def build_tenders() -> list[dict]:
    tenders = []
    for _ in range(NUM_TENDERS):
        pub = random_datetime(SEED_DATE_START, date(2025, 6, 30))
        deadline = pub + timedelta(days=random.randint(14, 120))
        estimated = random_amount()
        status = random.choices(
            list(TenderStatus),
            weights=[20, 30, 40, 10],   # open/closed/awarded/cancelled
        )[0]
        tenders.append({
            "title":               f"{fake.bs().title()} — {fake.city()} {random.randint(2020,2025)}",
            "department":          random.choice(DEPARTMENTS),
            "estimated_value":     estimated,
            "currency":            "USD",
            "published_date":      pub,
            "deadline":            deadline,
            "category":            random.choice(CATEGORIES).value,
            "description":         fake.paragraph(nb_sentences=5),
            "source_document_url": f"https://tenders.example.gov/docs/{fake.uuid4()}.pdf",
            "status":              status.value,
        })
    return tenders


# ---------------------------------------------------------------------------
# Bid generation
# ---------------------------------------------------------------------------

def build_bids(tender_ids: list[int], vendor_ids: list[int]) -> list[dict]:
    bids = []
    for tid in tender_ids:
        n_bids = random.randint(BIDS_PER_TENDER_MIN, BIDS_PER_TENDER_MAX)
        bidders = random.sample(vendor_ids, min(n_bids, len(vendor_ids)))
        winner_idx = random.randint(0, len(bidders) - 1)
        base_amount = random_amount(50_000, 10_000_000)
        for i, vid in enumerate(bidders):
            sub_date = random_datetime(SEED_DATE_START, date(2025, 12, 31))
            bids.append({
                "tender_id":       tid,
                "vendor_id":       vid,
                "bid_amount":      round(base_amount * random.uniform(0.7, 1.3), 2),
                "submission_date": sub_date,
                "is_winner":       (i == winner_idx),
                "technical_score": round(random.uniform(40, 100), 1),
                "financial_score": round(random.uniform(40, 100), 1),
            })
    return bids


# ---------------------------------------------------------------------------
# Risk assessment generation
# ---------------------------------------------------------------------------

def build_risk_assessments(tender_ids: list[int]) -> list[dict]:
    assessments = []
    for tid in tender_ids:
        # ~15% critical, 20% high, 35% medium, 30% low
        score = random.choices(
            [random.uniform(0.75, 1.0),
             random.uniform(0.50, 0.75),
             random.uniform(0.25, 0.50),
             random.uniform(0.0,  0.25)],
            weights=[15, 20, 35, 30],
        )[0]
        score  = round(score, 4)
        cat    = score_to_category(score)
        explanation = {
            "bid_spread":        round(random.uniform(0, 0.5),  3),
            "single_bid":        round(random.uniform(0, 0.3),  3),
            "deadline_rush":     round(random.uniform(0, 0.2),  3),
            "vendor_overlap":    round(random.uniform(0, 0.4),  3),
            "budget_deviation":  round(random.uniform(0, 0.35), 3),
        }
        assessments.append({
            "tender_id":        tid,
            "risk_score":       score,
            "risk_category":    cat,
            "model_version":    "seed-stub-0.1",
            "explanation_json": json.dumps(explanation),
        })
    return assessments


# ---------------------------------------------------------------------------
# VendorRelationship generation from clusters
# ---------------------------------------------------------------------------

def build_vendor_relationships(
    db_vendors: list[Vendor],
    cluster_vendor_ids: list[list[int]],  # list indices into db_vendors
) -> list[dict]:
    """
    For each collusion cluster, create edges between every pair:
      - shared_address  → always
      - shared_director → always (they were assigned shared directors above)
    """
    relationships = []
    seen: set[frozenset] = set()

    for cluster_indices in cluster_vendor_ids:
        cluster_vendors = [db_vendors[i] for i in cluster_indices]
        for i, va in enumerate(cluster_vendors):
            for vb in cluster_vendors[i + 1:]:
                key = frozenset({va.id, vb.id})
                if key in seen:
                    continue
                seen.add(key)

                first = random_date(date(2018, 1, 1), date(2022, 12, 31))
                last  = random_date(first, date(2025, 12, 31))

                relationships.append({
                    "vendor_a_id":      va.id,
                    "vendor_b_id":      vb.id,
                    "relationship_type": RelationshipType.SHARED_ADDRESS.value,
                    "confidence_score":  round(random.uniform(0.7, 1.0), 2),
                    "first_observed":    first,
                    "last_observed":     last,
                })
                relationships.append({
                    "vendor_a_id":      va.id,
                    "vendor_b_id":      vb.id,
                    "relationship_type": RelationshipType.SHARED_DIRECTOR.value,
                    "confidence_score":  round(random.uniform(0.7, 1.0), 2),
                    "first_observed":    first,
                    "last_observed":     last,
                })

    # Also scatter a few co_bid_history relationships among random pairs
    all_ids = [v.id for v in db_vendors]
    for _ in range(30):
        a, b = random.sample(all_ids, 2)
        key  = frozenset({a, b})
        if key in seen:
            continue
        seen.add(key)
        first = random_date(date(2018, 1, 1), date(2022, 12, 31))
        last  = random_date(first, date(2025, 12, 31))
        relationships.append({
            "vendor_a_id":      a,
            "vendor_b_id":      b,
            "relationship_type": RelationshipType.CO_BID_HISTORY.value,
            "confidence_score":  round(random.uniform(0.4, 0.9), 2),
            "first_observed":    first,
            "last_observed":     last,
        })

    return relationships


# ---------------------------------------------------------------------------
# Main seed routine
# ---------------------------------------------------------------------------

def seed(drop: bool = False) -> None:
    db: Session = SessionLocal()

    try:
        if drop:
            log.warning("--drop flag set: truncating all seeded tables...")
            for table in (
                "risk_assessments", "vendor_relationships",
                "bids", "tenders", "vendors",
            ):
                db.execute(__import__("sqlalchemy").text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))
            db.commit()
            log.info("Tables truncated.")

        # ── Vendors ───────────────────────────────────────────────────────
        log.info("Generating %d vendors...", NUM_VENDORS)
        vendor_dicts, cluster_vendor_ids = build_vendors()

        db_vendors: list[Vendor] = []
        skipped_vendors = 0
        for vd in vendor_dicts:
            existing = (
                db.query(Vendor)
                .filter(Vendor.registration_number == vd["registration_number"])
                .first()
            )
            if existing:
                db_vendors.append(existing)
                skipped_vendors += 1
                continue

            v = Vendor(
                name                = vd["name"],
                registration_number = vd["registration_number"],
                address             = vd["address"],
                incorporation_date  = vd["incorporation_date"],
                directors           = json.dumps(vd["directors"]),
                contact_email       = vd["contact_email"],
            )
            db.add(v)
            db.flush()
            db_vendors.append(v)

        db.commit()
        log.info("  → %d vendors written, %d skipped (already exist)",
                 len(db_vendors) - skipped_vendors, skipped_vendors)

        vendor_ids = [v.id for v in db_vendors]

        # ── Tenders ───────────────────────────────────────────────────────
        log.info("Generating %d tenders...", NUM_TENDERS)
        tender_dicts = build_tenders()

        db_tenders: list[Tender] = []
        skipped_tenders = 0
        for td in tender_dicts:
            existing = (
                db.query(Tender)
                .filter(Tender.title == td["title"])
                .first()
            )
            if existing:
                db_tenders.append(existing)
                skipped_tenders += 1
                continue

            t = Tender(
                title               = td["title"],
                department          = td["department"],
                estimated_value     = td["estimated_value"],
                currency            = td["currency"],
                published_date      = td["published_date"],
                deadline            = td["deadline"],
                category            = td["category"],
                description         = td["description"],
                source_document_url = td["source_document_url"],
                status              = td["status"],
            )
            db.add(t)
            db.flush()
            db_tenders.append(t)

        db.commit()
        log.info("  → %d tenders written, %d skipped",
                 len(db_tenders) - skipped_tenders, skipped_tenders)

        tender_ids = [t.id for t in db_tenders]

        # ── Bids ──────────────────────────────────────────────────────────
        log.info("Generating bids (~%d–%d per tender)...",
                 BIDS_PER_TENDER_MIN, BIDS_PER_TENDER_MAX)
        bid_dicts  = build_bids(tender_ids, vendor_ids)
        bids_written = 0
        bids_skipped = 0
        for bd in bid_dicts:
            existing = (
                db.query(Bid)
                .filter(
                    Bid.tender_id == bd["tender_id"],
                    Bid.vendor_id == bd["vendor_id"],
                )
                .first()
            )
            if existing:
                bids_skipped += 1
                continue
            db.add(Bid(**bd))
            bids_written += 1

        db.commit()
        log.info("  → %d bids written, %d skipped", bids_written, bids_skipped)

        # ── VendorRelationships ───────────────────────────────────────────
        log.info("Generating vendor relationships for %d clusters...", COLLUSION_CLUSTERS)
        rel_dicts = build_vendor_relationships(db_vendors, cluster_vendor_ids)
        rels_written = 0
        rels_skipped = 0
        for rd in rel_dicts:
            existing = (
                db.query(VendorRelationship)
                .filter(
                    VendorRelationship.vendor_a_id       == rd["vendor_a_id"],
                    VendorRelationship.vendor_b_id       == rd["vendor_b_id"],
                    VendorRelationship.relationship_type == rd["relationship_type"],
                )
                .first()
            )
            if existing:
                rels_skipped += 1
                continue
            db.add(VendorRelationship(**rd))
            rels_written += 1

        db.commit()
        log.info("  → %d relationships written, %d skipped", rels_written, rels_skipped)

        # ── Risk assessments ──────────────────────────────────────────────
        log.info("Generating risk assessments for %d tenders...", len(tender_ids))
        ra_dicts     = build_risk_assessments(tender_ids)
        ra_written   = 0
        ra_skipped   = 0
        for rad in ra_dicts:
            existing = (
                db.query(RiskAssessment)
                .filter(RiskAssessment.tender_id == rad["tender_id"])
                .first()
            )
            if existing:
                ra_skipped += 1
                continue
            db.add(RiskAssessment(**rad))
            ra_written += 1

        db.commit()
        log.info("  → %d risk assessments written, %d skipped", ra_written, ra_skipped)

        log.info("Seed complete ✓")

    except Exception:
        db.rollback()
        log.exception("Seed failed — transaction rolled back")
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed TenderGuard AI database")
    parser.add_argument(
        "--drop", action="store_true",
        help="Truncate seeded tables before inserting (destructive!)",
    )
    args = parser.parse_args()
    seed(drop=args.drop)
