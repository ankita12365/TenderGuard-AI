"""
Shared Leakage-Free Feature Engineering Pipeline — TenderGuard AI.

Single source of truth for ML feature definitions and calculations used by both:
  - Offline training (`scripts/train_models.py`)
  - Online live inference (`app/services/scoring.py` & `trained_model.py`)

Design guarantees:
  1. Zero target leakage: never reads anomaly_type, is_fraud, or collusion labels.
  2. Time-aware: category price statistics and department win histories are
     computed strictly from tenders published prior to the evaluated tender.
  3. Identical feature names, order, scales, and clipping in train and inference.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Sequence

import numpy as np
import pandas as pd

MODEL_FEATURES: list[str] = [
    "price_anomaly_zscore",   # |winning_amount - prior_cat_median| / prior_cat_std
    "price_spread_ratio",     # max_bid / min_bid (clipped [1, 20])
    "bid_count_norm",         # log1p(bid_count)
    "min_ratio",              # winning_amount / min_bid (clipped [0.1, 5])
    "bid_tightness",          # 1 - min(bid_spread / winning_amount, 1)
    "win_rate_dept",          # prior wins by vendor in dept / prior dept tenders
    "repeated_winner_flag",   # 1 if win_rate_dept > 0.40 else 0
]


def build_feature_vector(
    winning_amount: float,
    min_bid: float,
    max_bid: float,
    bid_count: int,
    bid_spread: float,
    win_rate_dept: float,
    category_median: float = 0.0,
    category_std: float = 1.0,
) -> dict[str, float]:
    """
    Build the canonical 7-feature dict for a single tender from raw bid statistics.
    """
    win_amt = max(float(winning_amount or 0.0), 1.0)
    min_b = max(float(min_bid or 0.0), 1.0)
    max_b = max(float(max_bid or 0.0), min_b)
    bc = max(int(bid_count or 1), 1)
    spread = max(float(bid_spread or 0.0), 0.0)
    wr = min(max(float(win_rate_dept or 0.0), 0.0), 1.0)

    cat_med = float(category_median) if category_median and category_median > 0 else win_amt
    cat_s = float(category_std) if category_std and category_std > 1e-6 else 1.0

    price_z = min(abs((win_amt - cat_med) / cat_s), 10.0)
    spread_r = min(max(max_b / min_b, 1.0), 20.0)
    bc_norm = math.log1p(bc)
    min_r = min(max(win_amt / min_b, 0.1), 5.0)
    tightness = max(1.0 - min(spread / win_amt, 1.0), 0.0)

    return {
        "price_anomaly_zscore": round(price_z, 4),
        "price_spread_ratio":   round(spread_r, 4),
        "bid_count_norm":       round(bc_norm, 4),
        "min_ratio":            round(min_r, 4),
        "bid_tightness":        round(tightness, 4),
        "win_rate_dept":        round(wr, 4),
        "repeated_winner_flag": 1 if wr > 0.40 else 0,
    }


def compute_time_aware_dataset_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute leakage-free, strictly time-aware features for a DataFrame of tenders.

    Rows are processed in chronological `published_date` order. At each tender t:
      - Category median/std are computed strictly from tenders in the same category
        with published_date < t.published_date (using an expanding historical window).
      - Department win rate is computed strictly from prior tenders in the same
        department with published_date < t.published_date.
      - Rows sharing the exact same published_date do not leak into each other.
    """
    work = df.copy()
    work["winning_amount"] = pd.to_numeric(work["winning_amount"], errors="coerce").fillna(0.0)
    work["min_bid"] = pd.to_numeric(work["min_bid"], errors="coerce").fillna(1.0).clip(lower=1.0)
    work["max_bid"] = pd.to_numeric(work["max_bid"], errors="coerce").fillna(1.0).clip(lower=1.0)
    work["bid_count"] = pd.to_numeric(work["bid_count"], errors="coerce").fillna(1).clip(lower=1)
    work["bid_spread"] = pd.to_numeric(work["bid_spread"], errors="coerce").fillna(0.0).clip(lower=0.0)
    work["published_date_dt"] = pd.to_datetime(work.get("published_date"), errors="coerce")

    # Sort chronologically while preserving deterministic tie-break
    work["_orig_idx"] = work.index
    work = work.sort_values(["published_date_dt", "_orig_idx"], na_position="last")

    # Historical accumulators updated only after each date batch completes
    cat_history: dict[str, list[float]] = defaultdict(list)
    dept_total: dict[str, int] = defaultdict(int)
    vendor_dept_wins: dict[tuple[str, str], int] = defaultdict(int)

    # Cache category stats per category until updated
    cat_stats_cache: dict[str, tuple[float, float]] = {}

    rows_out: dict[int, dict[str, float]] = {}

    # Group by exact timestamp so same-day tenders don't peek at each other
    current_date = object()
    pending_updates: list[tuple[str, float, str, str]] = []

    def _flush_pending() -> None:
        dirty_cats: set[str] = set()
        for cat_k, win_v, dept_k, vend_k in pending_updates:
            if win_v > 0:
                cat_history[cat_k].append(win_v)
                dirty_cats.add(cat_k)
            dept_total[dept_k] += 1
            vendor_dept_wins[(vend_k, dept_k)] += 1
        for cat_k in dirty_cats:
            vals = np.array(cat_history[cat_k], dtype=float)
            med = float(np.median(vals))
            std = float(np.std(vals)) if len(vals) > 1 else 1.0
            cat_stats_cache[cat_k] = (med, std if std > 1e-6 else 1.0)
        pending_updates.clear()

    for _, row in work.iterrows():
        orig_idx = row["_orig_idx"]
        dt = row["published_date_dt"]
        dt_key = dt.isoformat() if pd.notna(dt) else "__NAT__"

        if dt_key != current_date:
            _flush_pending()
            current_date = dt_key

        cat = str(row.get("category") or "other")
        dept = str(row.get("department") or "")
        vendor = str(row.get("winning_vendor_id") or "")
        win_amt = float(row["winning_amount"])

        # Prior-only category price distribution
        if cat in cat_stats_cache and len(cat_history[cat]) >= 3:
            cat_med, cat_std = cat_stats_cache[cat]
        else:
            cat_med, cat_std = win_amt, 1.0

        # Prior-only vendor win rate in department
        prior_dept_total = dept_total.get(dept, 0)
        prior_vendor_wins = vendor_dept_wins.get((vendor, dept), 0)
        win_rate = (prior_vendor_wins / prior_dept_total) if prior_dept_total > 0 else 0.0

        rows_out[orig_idx] = build_feature_vector(
            winning_amount=win_amt,
            min_bid=float(row["min_bid"]),
            max_bid=float(row["max_bid"]),
            bid_count=int(row["bid_count"]),
            bid_spread=float(row["bid_spread"]),
            win_rate_dept=win_rate,
            category_median=cat_med,
            category_std=cat_std,
        )

        pending_updates.append((cat, win_amt, dept, vendor))

    _flush_pending()

    feat_df = pd.DataFrame.from_dict(rows_out, orient="index").reindex(df.index)
    return feat_df[MODEL_FEATURES]
