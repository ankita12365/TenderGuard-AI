"""
Shared Leakage-Free Feature Engineering Pipeline — TenderGuard AI.

Single source of truth for ML feature definitions and calculations used by both:
  - Offline training (`scripts/train_models.py`)
  - Online live inference (`app/services/scoring.py` & `trained_model.py`)

Design guarantees:
  1. Zero target leakage: never reads anomaly_type, is_fraud, or collusion labels.
  2. Time-aware: category price statistics, department win histories, concentration,
     rotation, and co-bidding graphs are computed strictly from tenders available
     prior to the evaluated tender (effective_timestamp < t.effective_timestamp).
  3. Identical feature names, order, scales, windows, and clipping in train and inference.
  4. Separates award-only features (`MODEL_FEATURES`, 9 features) from full-bid and
     vendor-relationship features (`RELATIONAL_FEATURES`, 4 features).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict, deque
from typing import Any, Sequence

import numpy as np
import pandas as pd

# Shared rolling window for department win-history metrics (matches REPEATED_WINNER_WINDOW * 2)
WIN_HISTORY_WINDOW: int = 100

# Award-only + temporal concentration features (computable on both award-only CSV and live DB)
MODEL_FEATURES: list[str] = [
    "price_anomaly_zscore",     # |winning_amount - prior_cat_median| / prior_cat_std
    "price_spread_ratio",       # max_bid / min_bid (clipped [1, 20])
    "bid_count_norm",           # log1p(bid_count)
    "min_ratio",                # winning_amount / min_bid (clipped [0.1, 5])
    "bid_tightness",            # 1 - min(bid_spread / winning_amount, 1)
    "win_rate_dept",            # prior wins by vendor in dept / prior dept tenders (windowed)
    "repeated_winner_flag",     # 1 if win_rate_dept > 0.40 else 0
    "historical_concentration", # HHI of vendor win shares in prior dept window [0, 1]
    "bid_rotation_frequency",   # Cyclical / alternating winner-switching rate in prior dept window [0, 1]
]

# Full-bid & corporate relationship features (computable when full bid tables & VendorRelationship exist)
RELATIONAL_FEATURES: list[str] = [
    "co_bidding_frequency",          # Normalized max prior co-bidding count among tender's bidders [0, 1]
    "jaccard_similarity",            # Max prior tender-set Jaccard similarity among tender's bidders [0, 1]
    "community_density",             # Edge density of prior co-bidding subgraph among tender's bidders [0, 1]
    "vendor_relationship_evidence",  # Max confidence of observed corporate/director/address links [0, 1]
]

FULL_MODEL_FEATURES: list[str] = MODEL_FEATURES + RELATIONAL_FEATURES


def compute_dept_history_metrics(
    prior_winners: Sequence[Any],
    current_winner: Any = None,
) -> tuple[float, float, float]:
    """
    Compute (win_rate_dept, historical_concentration_hhi, bid_rotation_frequency)
    from a chronologically ordered sequence of prior winning vendor IDs
    (bounded to WIN_HISTORY_WINDOW).
    """
    window = [str(w) for w in list(prior_winners)[-WIN_HISTORY_WINDOW:] if w is not None and str(w) != ""]
    n = len(window)
    if n == 0:
        return 0.0, 0.0, 0.0

    counts = Counter(window)
    cur_key = str(current_winner) if current_winner is not None else ""
    win_rate = (counts.get(cur_key, 0) / n) if cur_key else 0.0

    # Herfindahl-Hirschman Index (HHI): sum of squared market shares in [1/n, 1]
    if n >= 2:
        hhi = sum((c / n) ** 2 for c in counts.values())
    else:
        hhi = 0.0

    # Bid rotation frequency: fraction of consecutive transitions where a repeat vendor
    # alternates with another repeat vendor (A -> B -> A or A -> B -> C -> A)
    if n >= 4:
        repeat_vendors = {v for v, c in counts.items() if c >= 2}
        if len(repeat_vendors) >= 2:
            alternating_steps = 0
            for i in range(1, n):
                prev_v, curr_v = window[i - 1], window[i]
                if prev_v != curr_v and prev_v in repeat_vendors and curr_v in repeat_vendors:
                    alternating_steps += 1
            rotation_freq = alternating_steps / (n - 1)
        else:
            rotation_freq = 0.0
    else:
        rotation_freq = 0.0

    return (
        round(min(max(win_rate, 0.0), 1.0), 4),
        round(min(max(hhi, 0.0), 1.0), 4),
        round(min(max(rotation_freq, 0.0), 1.0), 4),
    )


def compute_relational_features(
    bidder_ids: Sequence[Any],
    prior_bidder_tenders: dict[Any, set[int]],
    relationships: Sequence[dict[str, Any]],
) -> dict[str, float]:
    """
    Compute observable full-bid & vendor-relationship features strictly from prior
    co-bidding sets and observed VendorRelationship records (zero label access).
    """
    unique_bidders = list(dict.fromkeys(b for b in bidder_ids if b is not None))
    k = len(unique_bidders)
    if k < 2:
        return {f: 0.0 for f in RELATIONAL_FEATURES}

    # Inverted index (prior_tender_id -> participating bidders) avoids O(V^2) scans
    # when most bidder pairs share zero tenders.
    shared_counts: Counter[tuple[Any, Any]] = Counter()
    tender_to_bidders: dict[int, list[int]] = defaultdict(list)
    for idx, u in enumerate(unique_bidders):
        for tid in prior_bidder_tenders.get(u, ()):
            tender_to_bidders[tid].append(idx)

    for b_indices in tender_to_bidders.values():
        m = len(b_indices)
        if m < 2:
            continue
        for a_pos in range(m):
            ia = b_indices[a_pos]
            for b_pos in range(a_pos + 1, m):
                ib = b_indices[b_pos]
                pair = (ia, ib) if ia < ib else (ib, ia)
                shared_counts[pair] += 1

    max_co_bids = 0
    max_jaccard = 0.0
    co_bid_edges = len(shared_counts)
    total_pairs = k * (k - 1) // 2

    for (ia, ib), inter in shared_counts.items():
        if inter > max_co_bids:
            max_co_bids = inter
        len_u = len(prior_bidder_tenders.get(unique_bidders[ia], ()))
        len_v = len(prior_bidder_tenders.get(unique_bidders[ib], ()))
        union = len_u + len_v - inter
        jacc = inter / union if union > 0 else 0.0
        if jacc > max_jaccard:
            max_jaccard = jacc

    co_bidding_freq = min(max_co_bids / 5.0, 1.0)
    community_density = (co_bid_edges / total_pairs) if total_pairs > 0 else 0.0

    bidder_set = set(unique_bidders)
    max_rel_conf = 0.0
    for rel in relationships:
        va = rel.get("vendor_a_id")
        vb = rel.get("vendor_b_id")
        if va in bidder_set and vb in bidder_set and va != vb:
            conf = float(rel.get("confidence_score") or 0.5)
            if conf > max_rel_conf:
                max_rel_conf = conf

    return {
        "co_bidding_frequency":         round(min(max(co_bidding_freq, 0.0), 1.0), 4),
        "jaccard_similarity":           round(min(max(max_jaccard, 0.0), 1.0), 4),
        "community_density":            round(min(max(community_density, 0.0), 1.0), 4),
        "vendor_relationship_evidence": round(min(max(max_rel_conf, 0.0), 1.0), 4),
    }


def build_feature_vector(
    winning_amount: float,
    min_bid: float,
    max_bid: float,
    bid_count: int,
    bid_spread: float,
    win_rate_dept: float,
    category_median: float = 0.0,
    category_std: float = 1.0,
    historical_concentration: float = 0.0,
    bid_rotation_frequency: float = 0.0,
) -> dict[str, float]:
    """
    Build the canonical 9-feature award-only dict for a single tender from raw bid
    and prior-window statistics.
    """
    win_amt = max(float(winning_amount or 0.0), 1.0)
    min_b = max(float(min_bid or 0.0), 1.0)
    max_b = max(float(max_bid or 0.0), min_b)
    bc = max(int(bid_count or 1), 1)
    spread = max(float(bid_spread or 0.0), 0.0)
    wr = min(max(float(win_rate_dept or 0.0), 0.0), 1.0)
    hhi = min(max(float(historical_concentration or 0.0), 0.0), 1.0)
    rot = min(max(float(bid_rotation_frequency or 0.0), 0.0), 1.0)

    cat_med = float(category_median) if category_median and category_median > 0 else win_amt
    cat_s = float(category_std) if category_std and category_std > 1e-6 else 1.0

    price_z = min(abs((win_amt - cat_med) / cat_s), 10.0)
    spread_r = min(max(max_b / min_b, 1.0), 20.0)
    bc_norm = math.log1p(bc)
    min_r = min(max(win_amt / min_b, 0.1), 5.0)
    tightness = max(1.0 - min(spread / win_amt, 1.0), 0.0)

    return {
        "price_anomaly_zscore":     round(price_z, 4),
        "price_spread_ratio":       round(spread_r, 4),
        "bid_count_norm":           round(bc_norm, 4),
        "min_ratio":                round(min_r, 4),
        "bid_tightness":            round(tightness, 4),
        "win_rate_dept":            round(wr, 4),
        "repeated_winner_flag":     1 if wr > 0.40 else 0,
        "historical_concentration": round(hhi, 4),
        "bid_rotation_frequency":   round(rot, 4),
    }


def resolve_effective_timestamps(df: pd.DataFrame) -> pd.Series:
    """
    Resolve information availability timestamp per tender row using the earliest
    post-submission availability proxy available:
      award_date -> deadline -> published_date -> created_at
    """
    ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    for col in ("award_date", "deadline", "published_date", "created_at"):
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce", utc=True).dt.tz_localize(None)
            ts = ts.fillna(parsed)
    return ts


def compute_time_aware_dataset_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute leakage-free, strictly time-aware features for a DataFrame of tenders.

    Rows are processed in chronological `effective_timestamp` order. At each tender t:
      - Category median/std are computed strictly from prior tenders' `winning_amount`
        in the same category with effective_timestamp < t.effective_timestamp.
      - Department win rate, historical concentration (HHI), and bid rotation frequency
        are computed strictly from the prior WIN_HISTORY_WINDOW tenders in the same
        department with effective_timestamp < t.effective_timestamp.
      - Rows sharing the exact same effective_timestamp do not leak into each other.
    """
    work = df.copy()
    work["winning_amount"] = pd.to_numeric(work["winning_amount"], errors="coerce").fillna(0.0)
    work["min_bid"] = pd.to_numeric(work["min_bid"], errors="coerce").fillna(1.0).clip(lower=1.0)
    work["max_bid"] = pd.to_numeric(work["max_bid"], errors="coerce").fillna(1.0).clip(lower=1.0)
    work["bid_count"] = pd.to_numeric(work["bid_count"], errors="coerce").fillna(1).clip(lower=1)
    work["bid_spread"] = pd.to_numeric(work["bid_spread"], errors="coerce").fillna(0.0).clip(lower=0.0)
    work["effective_ts"] = resolve_effective_timestamps(work)

    # Sort chronologically while preserving deterministic tie-break
    work["_orig_idx"] = work.index
    work = work.sort_values(["effective_ts", "_orig_idx"], na_position="last")

    # Historical accumulators updated only after each timestamp batch completes
    cat_history: dict[str, list[float]] = defaultdict(list)
    dept_win_queue: dict[str, deque[str]] = defaultdict(lambda: deque(maxlen=WIN_HISTORY_WINDOW))
    cat_stats_cache: dict[str, tuple[float, float]] = {}

    rows_out: dict[int, dict[str, float]] = {}

    current_ts = object()
    pending_updates: list[tuple[str, float, str, str]] = []

    def _flush_pending() -> None:
        dirty_cats: set[str] = set()
        for cat_k, win_v, dept_k, vend_k in pending_updates:
            if win_v > 0:
                cat_history[cat_k].append(win_v)
                dirty_cats.add(cat_k)
            if vend_k:
                dept_win_queue[dept_k].append(vend_k)
        for cat_k in dirty_cats:
            vals = np.array(cat_history[cat_k], dtype=float)
            med = float(np.median(vals))
            std = float(np.std(vals)) if len(vals) > 1 else 1.0
            cat_stats_cache[cat_k] = (med, std if std > 1e-6 else 1.0)
        pending_updates.clear()

    for _, row in work.iterrows():
        orig_idx = row["_orig_idx"]
        dt = row["effective_ts"]
        dt_key = dt.isoformat() if pd.notna(dt) else "__NAT__"

        if dt_key != current_ts:
            _flush_pending()
            current_ts = dt_key

        cat = str(row.get("category") or "other")
        dept = str(row.get("department") or "")
        vendor = str(row.get("winning_vendor_id") or "")
        win_amt = float(row["winning_amount"])

        # Prior-only category winning_amount distribution
        if cat in cat_stats_cache and len(cat_history[cat]) >= 3:
            cat_med, cat_std = cat_stats_cache[cat]
        else:
            cat_med, cat_std = win_amt, 1.0

        # Prior-only windowed department win rate, concentration (HHI), and rotation frequency
        win_rate, hhi, rot_freq = compute_dept_history_metrics(dept_win_queue[dept], vendor)

        rows_out[orig_idx] = build_feature_vector(
            winning_amount=win_amt,
            min_bid=float(row["min_bid"]),
            max_bid=float(row["max_bid"]),
            bid_count=int(row["bid_count"]),
            bid_spread=float(row["bid_spread"]),
            win_rate_dept=win_rate,
            category_median=cat_med,
            category_std=cat_std,
            historical_concentration=hhi,
            bid_rotation_frequency=rot_freq,
        )

        pending_updates.append((cat, win_amt, dept, vendor))

    _flush_pending()

    feat_df = pd.DataFrame.from_dict(rows_out, orient="index").reindex(df.index)
    return feat_df[MODEL_FEATURES]
