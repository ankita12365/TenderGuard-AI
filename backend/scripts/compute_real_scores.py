"""
Computes REAL detector sub-scores from the database (not mocked values)
and merges them into ml/labeled_dataset.csv, replacing any placeholder columns.
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
from collections import defaultdict

from app.core.database import SessionLocal
from app.models import Tender, Bid, VendorRelationship

from app.services.ml import price_detector, winner_detector, relation_detector
from app.services.detectors.rigging import rotation_detector, cover_detector, complementary_detector

WINDOW_SIZE = 20


def main():
    db = SessionLocal()

    print("Loading tenders...")
    tenders = db.query(Tender.id, Tender.department, Tender.category, Tender.published_date).all()
    tenders_df = pd.DataFrame(tenders, columns=["tender_id", "department", "category", "published_date"])
    tenders_df["category"] = tenders_df["category"].apply(lambda c: c.value if hasattr(c, "value") else c)
    tenders_df["published_date"] = pd.to_datetime(tenders_df["published_date"])

    print("Loading bids...")
    bids = db.query(Bid.tender_id, Bid.vendor_id, Bid.bid_amount, Bid.is_winner).all()
    bids_df = pd.DataFrame(bids, columns=["tender_id", "vendor_id", "bid_amount", "is_winner"])

    print("Loading vendor relationships...")
    rels = db.query(
        VendorRelationship.vendor_a_id,
        VendorRelationship.vendor_b_id,
        VendorRelationship.relationship_type,
        VendorRelationship.confidence_score,
    ).all()
    rel_records = []
    for a, b, rtype, conf in rels:
        rel_records.append({
            "vendor_a_id": a,
            "vendor_b_id": b,
            "relationship_type": rtype.value if hasattr(rtype, "value") else rtype,
            "confidence_score": conf,
        })

    pair_index = defaultdict(list)
    for r in rel_records:
        key = frozenset((r["vendor_a_id"], r["vendor_b_id"]))
        pair_index[key].append(r)

    bids_by_tender = defaultdict(list)
    for row in bids_df.itertuples(index=False):
        bids_by_tender[row.tender_id].append({
            "vendor_id": row.vendor_id,
            "bid_amount": row.bid_amount,
            "is_winner": row.is_winner,
        })

    tender_category = dict(zip(tenders_df.tender_id, tenders_df.category))
    category_bids = defaultdict(list)
    for row in bids_df.itertuples(index=False):
        cat = tender_category.get(row.tender_id)
        category_bids[cat].append({"bid_amount": row.bid_amount})

    winner_by_tender = {}
    winners_only = bids_df[bids_df.is_winner == True]
    for tid, group in winners_only.groupby("tender_id"):
        winner_by_tender[tid] = group.iloc[0]["vendor_id"]

    tenders_sorted = tenders_df.sort_values("published_date")
    dept_win_seq = defaultdict(list)
    for row in tenders_sorted.itertuples(index=False):
        w = winner_by_tender.get(row.tender_id)
        dept_win_seq[row.department].append({"tender_id": row.tender_id, "winning_vendor_id": w})

    dept_pos = {}
    for dept, seq in dept_win_seq.items():
        for idx, entry in enumerate(seq):
            dept_pos[entry["tender_id"]] = (dept, idx)

    print(f"Scoring {len(tenders_df)} tenders...")
    results = []
    for i, row in enumerate(tenders_df.itertuples(index=False)):
        tid = row.tender_id
        cat = row.category

        t_bids = bids_by_tender.get(tid, [])
        hist_bids = category_bids.get(cat, [])

        price_score, _ = price_detector.score(t_bids, hist_bids)

        winner_id = winner_by_tender.get(tid)
        dept, pos = dept_pos.get(tid, (row.department, 0))
        seq = dept_win_seq.get(dept, [])
        prior = seq[:pos]
        win_history = list(reversed(prior))[:WINDOW_SIZE]

        winner_score, _ = winner_detector.score(winner_id, dept, win_history)
        rotation_score, _ = rotation_detector.score(winner_id, win_history, window_size=WINDOW_SIZE)

        bidder_ids = [b["vendor_id"] for b in t_bids if b.get("vendor_id") is not None]
        relevant_rels = []
        seen = set()
        for a_idx in range(len(bidder_ids)):
            for b_idx in range(a_idx + 1, len(bidder_ids)):
                key = frozenset((bidder_ids[a_idx], bidder_ids[b_idx]))
                for r in pair_index.get(key, []):
                    rid = (r["vendor_a_id"], r["vendor_b_id"], r["relationship_type"])
                    if rid not in seen:
                        seen.add(rid)
                        relevant_rels.append(r)
        relation_score, _ = relation_detector.score(bidder_ids, relevant_rels)

        cover_score, _ = cover_detector.score(t_bids, None)
        complementary_score, _ = complementary_detector.score(t_bids)

        results.append({
            "tender_id": tid,
            "price_anomaly_score": price_score,
            "repeated_winner_score": winner_score,
            "vendor_relation_score": relation_score,
            "bid_rotation_score": rotation_score,
            "cover_bidding_score": cover_score,
            "complementary_bidding_score": complementary_score,
        })

        if i % 2000 == 0:
            print(f"  ...{i}/{len(tenders_df)}")

    scores_df = pd.DataFrame(results)

    print("Merging into labeled_dataset.csv...")
    labeled = pd.read_csv("ml/labeled_dataset.csv")
    drop_cols = [c for c in scores_df.columns if c != "tender_id" and c in labeled.columns]
    labeled = labeled.drop(columns=drop_cols)
    merged = labeled.merge(scores_df, on="tender_id", how="left")

    score_cols = [c for c in scores_df.columns if c != "tender_id"]
    merged[score_cols] = merged[score_cols].fillna(0.0)

    merged.to_csv("ml/labeled_dataset.csv", index=False)
    print(f"Done. Saved {len(merged)} rows with real detector scores.")
    print(merged[score_cols].describe())


if __name__ == "__main__":
    main()
