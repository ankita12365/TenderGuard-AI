#!/usr/bin/env python
"""
augment_with_synthetic_signals.py — Synthetic Augmentation Layer for TenderGuard AI.

Adds realistic synthetic signals on top of real Kaggle tenders:
  1. Synthetic losing bids (2-5 bids per tender, is_winner=False, source='synthetic').
  2. Synthetic vendor relationships (~15% of real vendors paired with shared directors/addresses,
     ground_truth_collusive=True, source='synthetic').
  3. Injected fraud patterns with ground truth labels (is_known_anomaly, anomaly_type):
     - price_outlier (~7% of tenders, losing bid >2.5x or <0.4x winning bid).
     - repeated_winner (5-8 vendors awarded >55% win rate in department).
     - vendor_collusion (co-bidding pairs on >=3 shared tenders).
     - none (negative class clean tenders).
  4. Labeled dataset summary report and CSV export to /backend/ml/labeled_dataset.csv.

All steps are seeded with fixed random_state for 100% reproducibility.

Usage:
  python scripts/augment_with_synthetic_signals.py [--seed 42] [--limit 5000] [--drop-synthetic]
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import random
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure backend / app is importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.tender import Tender, TenderStatus
from app.models.vendor import Vendor
from app.models.bid import Bid
from app.models.vendor_relationship import VendorRelationship, RelationshipType

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("synthetic_augment")

SAMPLE_DIRECTOR_NAMES = [
    "Tan Wei Ming", "Lim Chee Keong", "Lee Boon Heng", "Ng Siew Ling",
    "Goh Keng Swee", "Teo Ser Luck", "Ong Teng Cheong", "Chua Sock Koong",
    "Sim Ann", "Koh Poh Koon", "Chan Chun Sing", "Low Yen Ling",
    "Pritam Singh", "Sylvia Lim", "Tan Chuan Jin", "Grace Fu Hai Yien",
    "David Ong Kim Koon", "Jessica Tan Soon Neo", "Baey Yam Keng", "Desmond Lee Ti-Seng"
]

SAMPLE_SHARED_ADDRESSES = [
    "10 Marina Boulevard, #14-01 Marina Bay Financial Centre Tower 2, Singapore 018983",
    "8 Marina View, #22-03 Asia Square Tower 1, Singapore 018960",
    "1 Raffles Place, #30-01 One Raffles Place, Singapore 048616",
    "60 Paya Lebar Road, #07-15 Paya Lebar Square, Singapore 409051",
    "20 Cecil Street, #11-08 PLUS Building, Singapore 049705",
    "3 Temasek Avenue, #18-02 Centennial Tower, Singapore 039190",
    "18 Robinson Road, #12-00 18 Robinson, Singapore 048547",
    "79 Robinson Road, #20-01 CapitaSky, Singapore 068897",
    "1 Fusionopolis Way, #09-10 Connexis North Tower, Singapore 138632",
    "10 Changi Business Park Central 2, #04-01 Hansapoint, Singapore 486030"
]


# ---------------------------------------------------------------------------
# Augmentation Engine
# ---------------------------------------------------------------------------
def augment_real_tenders(
    seed: int = 42,
    limit: Optional[int] = None,
    drop_synthetic: bool = False,
    output_csv: Optional[str] = None,
    batch_size: int = 3000,
) -> Dict[str, Any]:
    """
    Main augmentation pipeline.
    """
    random.seed(seed)
    np.random.seed(seed)
    log.info("Starting synthetic augmentation pipeline (random_seed=%d)...", seed)

    db: Session = SessionLocal()

    # Drop existing synthetic bids and relationships if requested
    if drop_synthetic:
        log.warning("Dropping existing synthetic bids and vendor relationships...")
        db.execute(text("DELETE FROM bids WHERE source = 'synthetic';"))
        db.execute(text("DELETE FROM vendor_relationships WHERE source = 'synthetic';"))
        db.execute(text("UPDATE tenders SET is_known_anomaly = false, anomaly_type = 'none' WHERE source = 'kaggle_real';"))
        db.commit()
        log.info("Prior synthetic augmentation data cleared.")

    # 1. Fetch real vendors
    log.info("Fetching real vendors (source='kaggle_real')...")
    vendors_res = db.execute(text("SELECT id, name FROM vendors WHERE source = 'kaggle_real' ORDER BY id;")).fetchall()
    all_real_vendors = [(r[0], r[1]) for r in vendors_res]
    vendor_ids = [v[0] for v in all_real_vendors]
    vendor_map = {v[0]: v[1] for v in all_real_vendors}
    log.info("Found %d real vendors.", len(all_real_vendors))

    if not all_real_vendors:
        db.close()
        raise RuntimeError("No real vendors found with source='kaggle_real'. Please run import_kaggle_dataset.py first.")

    # 2. Fetch real tenders with winning bids
    log.info("Fetching real tenders and winning bids...")
    tenders_query = """
        SELECT t.id, t.title, t.department, t.category, t.estimated_value, t.published_date,
               b.id as winning_bid_id, b.vendor_id as winning_vendor_id, b.bid_amount as winning_amount
        FROM tenders t
        JOIN bids b ON b.tender_id = t.id AND b.is_winner = true
        WHERE t.source = 'kaggle_real'
        ORDER BY t.id
    """
    if limit:
        tenders_query += f" LIMIT {limit}"

    tenders_res = db.execute(text(tenders_query)).fetchall()
    log.info("Loaded %d real tenders to augment.", len(tenders_res))

    if not tenders_res:
        db.close()
        raise RuntimeError("No real tenders found. Please run import_kaggle_dataset.py first.")

    tender_records = []
    for r in tenders_res:
        tender_records.append({
            "id": r[0],
            "title": r[1],
            "department": r[2] or "Unknown Department",
            "category": r[3] or "other",
            "estimated_value": float(r[4]) if r[4] is not None else 0.0,
            "published_date": r[5],
            "winning_bid_id": r[6],
            "winning_vendor_id": r[7],
            "winning_amount": float(r[8]),
            "anomaly_type": "none",
            "is_known_anomaly": False,
        })

    # -----------------------------------------------------------------------
    # Step 1: Synthetic Vendor Relationships (~15% of vendors)
    # -----------------------------------------------------------------------
    log.info("Synthesizing vendor relationships across ~15% of real vendors...")
    num_vendors = len(all_real_vendors)
    num_rel_vendors = int(num_vendors * 0.15)
    selected_vendor_indices = random.sample(range(num_vendors), num_rel_vendors)
    rel_vendor_ids = [all_real_vendors[i][0] for i in selected_vendor_indices]

    # Group into pairs and triples to create shared directors/addresses
    vendor_updates: Dict[int, Dict[str, Any]] = {}
    relationships_to_insert: List[Dict[str, Any]] = []
    collusive_pairs: List[Tuple[int, int]] = []
    existing_edges: Set[Tuple[int, int]] = set()

    for i in range(0, len(rel_vendor_ids) - 1, 2):
        v1 = rel_vendor_ids[i]
        v2 = rel_vendor_ids[i + 1]
        v_min, v_max = min(v1, v2), max(v1, v2)
        if (v_min, v_max) in existing_edges:
            continue
        existing_edges.add((v_min, v_max))
        collusive_pairs.append((v_min, v_max))

        # 50% shared director, 50% shared address (some both)
        rel_choice = random.choice(["director", "address", "both"])
        shared_directors = None
        shared_address = None

        if rel_choice in ("director", "both"):
            d_name = random.choice(SAMPLE_DIRECTOR_NAMES)
            shared_directors = json.dumps([d_name, f"Director {random.randint(100, 999)}"])
            relationships_to_insert.append({
                "vendor_a_id": v_min,
                "vendor_b_id": v_max,
                "relationship_type": RelationshipType.SHARED_DIRECTOR.value,
                "confidence_score": round(random.uniform(0.90, 0.99), 2),
                "source": "synthetic",
                "ground_truth_collusive": True,
            })

        if rel_choice in ("address", "both"):
            shared_address = random.choice(SAMPLE_SHARED_ADDRESSES)
            relationships_to_insert.append({
                "vendor_a_id": v_min,
                "vendor_b_id": v_max,
                "relationship_type": RelationshipType.SHARED_ADDRESS.value,
                "confidence_score": round(random.uniform(0.92, 1.0), 2),
                "source": "synthetic",
                "ground_truth_collusive": True,
            })

        # Record vendor profile updates
        for vid in (v_min, v_max):
            if vid not in vendor_updates:
                vendor_updates[vid] = {}
            if shared_directors:
                vendor_updates[vid]["directors"] = shared_directors
            if shared_address:
                vendor_updates[vid]["address"] = shared_address

    log.info("Generated %d synthetic vendor relationship edges across %d vendors.",
             len(relationships_to_insert), len(vendor_updates))

    # Update vendor tables with shared directors/addresses
    log.info("Persisting synthetic vendor attributes...")
    for vid, vals in vendor_updates.items():
        set_clauses = []
        params = {"vid": vid}
        if "directors" in vals:
            set_clauses.append("directors = :directors")
            params["directors"] = vals["directors"]
        if "address" in vals:
            set_clauses.append("address = :address")
            params["address"] = vals["address"]
        if set_clauses:
            db.execute(text(f"UPDATE vendors SET {', '.join(set_clauses)} WHERE id = :vid"), params)
    db.commit()

    # Bulk insert vendor relationships
    if relationships_to_insert:
        for i in range(0, len(relationships_to_insert), batch_size):
            chunk = relationships_to_insert[i : i + batch_size]
            db.bulk_insert_mappings(VendorRelationship, chunk)
            db.commit()

    # -----------------------------------------------------------------------
    # Step 2: Injected Fraud Patterns (Collusion, Repeated Winner, Price Outlier)
    # -----------------------------------------------------------------------
    total_tenders = len(tender_records)
    log.info("Planning injected fraud patterns for %d tenders...", total_tenders)

    tender_by_id = {t["id"]: t for t in tender_records}
    labeled_tender_ids: Set[int] = set()

    # ── 2A. Vendor Collusion (~5% of tenders) ──────────────────────────────
    # For collusive pairs, ensure they co-bid on at least 3 shared tenders
    log.info("Injecting vendor collusion patterns (co-bidding pairs on >=3 shared tenders)...")
    collusive_tender_co_bidders: Dict[int, Tuple[int, int]] = {}
    
    # Pick active collusive pairs to assign to tenders
    candidate_tenders = list(tender_records)
    random.shuffle(candidate_tenders)

    collusion_target_pairs = collusive_pairs[: min(len(collusive_pairs), max(10, int(total_tenders * 0.05 / 3)))]
    t_idx = 0
    collusion_tender_count = 0

    for pair in collusion_target_pairs:
        v_a, v_b = pair
        # Assign 3 shared tenders to this pair
        for _ in range(3):
            if t_idx >= len(candidate_tenders):
                break
            t_cand = candidate_tenders[t_idx]
            t_idx += 1
            t_cand["is_known_anomaly"] = True
            t_cand["anomaly_type"] = "vendor_collusion"
            labeled_tender_ids.add(t_cand["id"])
            collusive_tender_co_bidders[t_cand["id"]] = (v_a, v_b)
            collusion_tender_count += 1

    log.info("Injected vendor collusion into %d tenders across %d vendor pairs.",
             collusion_tender_count, len(collusion_target_pairs))

    # ── 2B. Repeated Winners (pick 5-8 real vendors, win rate >55% in department)
    log.info("Injecting repeated winner patterns (5-8 vendors >55% win rate in department)...")
    dept_tenders_map = defaultdict(list)
    for t in tender_records:
        if t["id"] not in labeled_tender_ids:
            dept_tenders_map[t["department"]].append(t)

    # Filter departments with enough tenders (>= 15)
    eligible_depts = [d for d, t_list in dept_tenders_map.items() if len(t_list) >= 15]
    num_rw_vendors = min(7, len(eligible_depts))
    selected_depts = random.sample(eligible_depts, num_rw_vendors)
    selected_rw_vendors = random.sample(vendor_ids, num_rw_vendors)

    repeated_winner_tender_count = 0
    rw_winning_bid_reassignments: List[Tuple[int, int]] = []  # (bid_id, new_vendor_id)

    for dept, rw_vendor in zip(selected_depts, selected_rw_vendors):
        t_in_dept = dept_tenders_map[dept]
        # Target win rate: 60%
        target_wins = int(len(t_in_dept) * 0.60)
        target_wins = max(8, min(target_wins, len(t_in_dept)))

        for i in range(target_wins):
            t_target = t_in_dept[i]
            t_target["is_known_anomaly"] = True
            t_target["anomaly_type"] = "repeated_winner"
            t_target["winning_vendor_id"] = rw_vendor
            labeled_tender_ids.add(t_target["id"])
            rw_winning_bid_reassignments.append((t_target["winning_bid_id"], rw_vendor))
            repeated_winner_tender_count += 1

    log.info("Injected repeated winner pattern into %d tenders across %d vendor-department clusters.",
             repeated_winner_tender_count, num_rw_vendors)

    # ── 2C. Price Outliers (~7% of tenders) ────────────────────────────────
    log.info("Injecting price outliers into ~7% of remaining tenders...")
    unlabeled_tenders = [t for t in tender_records if t["id"] not in labeled_tender_ids]
    num_outliers = int(total_tenders * 0.07)
    selected_outlier_tenders = random.sample(unlabeled_tenders, min(num_outliers, len(unlabeled_tenders)))

    price_outlier_tender_ids = set()
    for t in selected_outlier_tenders:
        t["is_known_anomaly"] = True
        t["anomaly_type"] = "price_outlier"
        labeled_tender_ids.add(t["id"])
        price_outlier_tender_ids.add(t["id"])

    log.info("Flagged %d tenders as price outliers (>2.5x or <0.4x winning bid).", len(price_outlier_tender_ids))

    # Remaining tenders stay clean (negative class)
    clean_count = total_tenders - len(labeled_tender_ids)
    log.info("Remaining %d clean tenders marked as anomaly_type='none' (negative class).", clean_count)

    # -----------------------------------------------------------------------
    # Step 3: Generate Synthetic Losing Bids (2-5 per tender)
    # -----------------------------------------------------------------------
    log.info("Generating synthetic losing bids (2-5 bids per tender)...")
    synthetic_bids_to_insert: List[Dict[str, Any]] = []

    # Apply reassignments for repeated winner winning bids
    if rw_winning_bid_reassignments:
        log.info("Updating %d winning bid records for repeated winners...", len(rw_winning_bid_reassignments))
        for bid_id, new_vendor_id in rw_winning_bid_reassignments:
            db.execute(
                text("UPDATE bids SET vendor_id = :vid, is_known_anomaly = true, anomaly_type = 'repeated_winner' WHERE id = :bid_id"),
                {"vid": new_vendor_id, "bid_id": bid_id}
            )
        db.commit()

    all_vendor_set = set(vendor_ids)

    # Prepare features for the ML labeled dataset export
    ml_rows: List[Dict[str, Any]] = []

    for t in tender_records:
        t_id = t["id"]
        winning_vendor = t["winning_vendor_id"]
        win_amt = t["winning_amount"]
        pub_date = t["published_date"]
        anom_type = t["anomaly_type"]

        # Number of losing bids: 2 to 5
        num_losing = random.randint(2, 5)

        # Vendors participating in this tender
        participating_vendors: Set[int] = {winning_vendor}
        losing_bid_amounts: List[float] = []

        # Check if this tender has collusive co-bidders
        collusive_vendor_for_bid = None
        if t_id in collusive_tender_co_bidders:
            v_a, v_b = collusive_tender_co_bidders[t_id]
            # Ensure the other vendor is placed as a losing bidder
            collusive_vendor_for_bid = v_b if winning_vendor == v_a else v_a
            if collusive_vendor_for_bid not in participating_vendors:
                participating_vendors.add(collusive_vendor_for_bid)

        # Select other losing vendors randomly
        needed_vendors = num_losing - (1 if collusive_vendor_for_bid else 0)
        potential_vendors = list(all_vendor_set - participating_vendors)
        chosen_losing_vendors = random.sample(potential_vendors, min(needed_vendors, len(potential_vendors)))
        if collusive_vendor_for_bid:
            chosen_losing_vendors.append(collusive_vendor_for_bid)

        # Determine if this tender gets a price outlier losing bid
        has_price_outlier = (t_id in price_outlier_tender_ids)
        outlier_bid_idx = random.randint(0, len(chosen_losing_vendors) - 1) if has_price_outlier else -1

        for idx, l_vendor in enumerate(chosen_losing_vendors):
            is_outlier_bid = (idx == outlier_bid_idx)
            is_collusion_bid = (l_vendor == collusive_vendor_for_bid)

            # Calculate bid amount
            if is_outlier_bid:
                # 50% high outlier (>2.5x), 50% low outlier (<0.4x)
                if random.random() < 0.5:
                    multiplier = random.uniform(2.6, 4.5)
                else:
                    multiplier = random.uniform(0.15, 0.38)
                l_amount = round(win_amt * multiplier, 2)
                bid_anomaly_type = "price_outlier"
                bid_is_anomaly = True
            elif is_collusion_bid:
                # Plausible cover bid (slightly higher than winning bid, 1.05x to 1.20x)
                multiplier = random.uniform(1.05, 1.20)
                l_amount = round(win_amt * multiplier, 2)
                bid_anomaly_type = "vendor_collusion"
                bid_is_anomaly = True
            else:
                # Normal competitive bid distribution (1.02x to 1.35x)
                # occasional aggressive bid (0.96x - 1.01x with low technical score)
                if random.random() < 0.15:
                    multiplier = random.uniform(0.96, 1.01)
                else:
                    multiplier = random.uniform(1.02, 1.35)
                l_amount = round(win_amt * multiplier, 2)
                bid_anomaly_type = "none"
                bid_is_anomaly = False

            losing_bid_amounts.append(l_amount)

            # Random submission date 1 to 14 days before published_date
            sub_date = pub_date - timedelta(days=random.randint(1, 14), hours=random.randint(0, 23)) if pub_date else None

            # Technical and financial scores
            tech_score = round(random.uniform(55.0, 88.0), 1) if not is_outlier_bid else round(random.uniform(40.0, 65.0), 1)
            fin_score = round(random.uniform(50.0, 85.0), 1)

            synthetic_bids_to_insert.append({
                "tender_id": t_id,
                "vendor_id": l_vendor,
                "bid_amount": l_amount,
                "submission_date": sub_date,
                "is_winner": False,
                "technical_score": tech_score,
                "financial_score": fin_score,
                "source": "synthetic",
                "is_known_anomaly": bid_is_anomaly,
                "anomaly_type": bid_anomaly_type,
            })

        # Calculate dataset statistics for this tender
        all_amounts = [win_amt] + losing_bid_amounts
        min_b = min(all_amounts)
        max_b = max(all_amounts)
        spread = round(max_b - min_b, 2)
        ratio = round(max_b / min_b, 2) if min_b > 0 else 1.0

        ml_rows.append({
            "tender_id": t_id,
            "title": t["title"],
            "department": t["department"],
            "category": t["category"],
            "estimated_value": t["estimated_value"],
            "published_date": str(pub_date)[:10] if pub_date else None,
            "winning_vendor_id": winning_vendor,
            "winning_vendor_name": vendor_map.get(winning_vendor, "Unknown"),
            "winning_amount": win_amt,
            "bid_count": len(all_amounts),
            "min_bid": min_b,
            "max_bid": max_b,
            "bid_spread": spread,
            "price_ratio_max_min": ratio,
            "has_collusive_bidders": (collusive_vendor_for_bid is not None),
            "is_known_anomaly": t["is_known_anomaly"],
            "anomaly_type": anom_type,
            "source": "kaggle_real",
        })

    log.info("Generated %d synthetic losing bids for %d tenders.", len(synthetic_bids_to_insert), len(tender_records))

    # Bulk insert synthetic bids
    log.info("Persisting synthetic bids in batches of %d...", batch_size)
    for i in range(0, len(synthetic_bids_to_insert), batch_size):
        chunk = synthetic_bids_to_insert[i : i + batch_size]
        db.bulk_insert_mappings(Bid, chunk)
        db.commit()

    # Update tenders table with ground truth anomaly labels
    log.info("Updating tender anomaly labels in DB...")
    tender_updates = [
        {"tid": t["id"], "is_anom": t["is_known_anomaly"], "anom_type": t["anomaly_type"]}
        for t in tender_records
    ]
    for i in range(0, len(tender_updates), batch_size):
        chunk = tender_updates[i : i + batch_size]
        # Use bulk update statement
        for item in chunk:
            db.execute(
                text("UPDATE tenders SET is_known_anomaly = :is_anom, anomaly_type = :anom_type WHERE id = :tid"),
                item
            )
        db.commit()

    db.close()

    # -----------------------------------------------------------------------
    # Step 4: Summary & CSV Export
    # -----------------------------------------------------------------------
    ml_df = pd.DataFrame(ml_rows)

    if not output_csv:
        output_dir = Path(__file__).resolve().parents[1] / "ml"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_csv = str(output_dir / "labeled_dataset.csv")

    ml_df.to_csv(output_csv, index=False)
    log.info("Labeled dataset exported to %s (%d rows).", output_csv, len(ml_df))

    # Compute summary metrics
    anomaly_counts = ml_df["anomaly_type"].value_counts().to_dict()
    total_labeled = len(ml_df)
    balance_percentages = {
        k: f"{(v / total_labeled) * 100:.2f}%" for k, v in anomaly_counts.items()
    }

    summary_report = {
        "random_seed": seed,
        "total_tenders": total_labeled,
        "total_synthetic_bids_generated": len(synthetic_bids_to_insert),
        "total_vendor_relationships_generated": len(relationships_to_insert),
        "anomaly_counts": anomaly_counts,
        "class_balance_percentages": balance_percentages,
        "labeled_dataset_path": output_csv,
    }

    print_labeled_summary(summary_report)
    return summary_report


def print_labeled_summary(report: Dict[str, Any]) -> None:
    """Formats and displays the labeled dataset evaluation summary."""
    print("\n" + "=" * 78)
    print(" TENDERGUARD AI — SYNTHETIC AUGMENTATION & LABELED DATASET SUMMARY ".center(78, "="))
    print("=" * 78)
    print(f"Random State Seed:                 {report['random_seed']} (Deterministic & Reproducible)")
    print(f"Total Tenders in Labeled Dataset:  {report['total_tenders']:,}")
    print(f"Synthetic Losing Bids Injected:    {report['total_synthetic_bids_generated']:,}")
    print(f"Synthetic Graph Edges Created:     {report['total_vendor_relationships_generated']:,}")
    print(f"Exported Labeled CSV:              {report['labeled_dataset_path']}")
    print("-" * 78)
    print(f"{'Anomaly Type':<26} {'Tender Count':<16} {'Percentage':<16} {'Role in ML Evaluation':<20}")
    print("-" * 78)

    roles = {
        "none": "Negative Class (Clean)",
        "price_outlier": "Price Anomaly Detection",
        "repeated_winner": "Monopoly / Recurrence Risk",
        "vendor_collusion": "Graph Collusion Detection",
    }

    for anom_type, count in report["anomaly_counts"].items():
        pct = report["class_balance_percentages"].get(anom_type, "")
        role = roles.get(anom_type, "Anomaly Class")
        print(f"{anom_type:<26} {count:<16,} {pct:<16} {role:<20}")

    print("=" * 78 + "\n")


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Augment real Kaggle tenders with synthetic signals and ground truth labels")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed for reproducible augmentation (default: 42)")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of real tenders to augment (useful for quick evaluation)")
    parser.add_argument("--drop-synthetic", action="store_true", help="Clear prior synthetic bids and relationships before augmenting")
    parser.add_argument("--output-csv", type=str, default=None, help="Output path for labeled_dataset.csv")
    parser.add_argument("--batch-size", type=int, default=3000, help="Batch size for database bulk operations")

    args = parser.parse_args()

    augment_real_tenders(
        seed=args.seed,
        limit=args.limit,
        drop_synthetic=args.drop_synthetic,
        output_csv=args.output_csv,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
