"""
ML detectors for TenderGuard AI — mid-semester scope.

Three independent, stateless detectors, each returning a 0-100 sub-score:

  PriceAnomalyDetector
      Uses scikit-learn Isolation Forest fitted on all bid amounts in the same
      tender category.  Falls back to z-score when < 6 bids exist (not enough
      for IsolationForest).  Higher score = more anomalous pricing.

  RepeatedWinnerDetector
      For the winning vendor on a tender, computes their win rate within the
      same department over the last N tenders (configurable via settings).
      Higher win concentration = higher score.

  VendorRelationshipDetector
      Checks whether any two bidders on a tender share a VendorRelationship
      record (shared director / address / bank account / co-bid history).
      Score is driven by the number of such pairs and their confidence scores.

All three are pure functions that accept plain Python dicts + lists —
no direct SQLAlchemy session dependency — so they are trivially testable
without a database.

The module-level instances (price_detector, winner_detector, relation_detector)
are imported by scoring.py.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

import numpy as np
from sklearn.ensemble import IsolationForest  # type: ignore

from app.core.config import settings

logger = logging.getLogger(__name__)


# ── Type aliases for the dicts passed in ─────────────────────────────────────
#
# BidDict:
#   tender_id, vendor_id, bid_amount, is_winner, technical_score, financial_score
#
# TenderDict:
#   id, category, department, estimated_value, status
#
# WinHistoryEntry:
#   tender_id, winning_vendor_id, department
#
# RelationshipDict:
#   vendor_a_id, vendor_b_id, relationship_type, confidence_score


# ---------------------------------------------------------------------------
# 1. Price Anomaly Detector
# ---------------------------------------------------------------------------

class PriceAnomalyDetector:
    """
    Flags bid amounts that are statistical outliers within a tender category.

    Algorithm
    ---------
    1. Collect all bid amounts for the category (from historical_bids list).
    2. If >= 6 samples: fit a fresh IsolationForest and score the
       current tender's bids.  IsolationForest.decision_function returns
       negative scores for outliers; we invert and normalise to 0-100.
    3. If < 6 samples: fall back to z-score.  |z| > 2 is flagged.
    4. Return the max outlier-ness across all bids on the tender (i.e. one
       bad bid is enough to raise the tender's sub-score).

    Parameters
    ----------
    contamination : float
        Expected fraction of outliers in historical data.  Loaded from settings.
    """

    def __init__(self) -> None:
        self.contamination: float = settings.ISOLATION_FOREST_CONTAMINATION

    # ------------------------------------------------------------------

    def _zscore_fallback(
        self,
        target_amounts: list[float],
        population: list[float],
    ) -> float:
        """Return 0-100 score based on worst z-score among target_amounts."""
        if len(population) < 2:
            return 0.0
        mu = np.mean(population)
        sigma = np.std(population)
        if sigma == 0:
            return 0.0
        worst_z = max(abs((a - mu) / sigma) for a in target_amounts)
        # z=0 → 0, z=2 → 50, z=4 → 100 (capped)
        return float(min(worst_z / 4.0 * 100, 100.0))

    def score(
        self,
        tender_bids: list[dict[str, Any]],
        historical_bids: list[dict[str, Any]],
        estimated_value: Optional[float] = None,
    ) -> tuple[float, dict[str, Any]]:
        """
        Compute a 0-100 price-anomaly sub-score for a single tender.

        Uses historical category winning bids (IsolationForest / z-score) when >= 2
        historical bids exist, and/or deviation from `estimated_value` when available.
        """
        if not tender_bids:
            return 0.0, {"method": "no_bids", "score": 0.0}

        target_amounts = [float(b["bid_amount"]) for b in tender_bids
                          if b.get("bid_amount") is not None]
        if not target_amounts:
            return 0.0, {"method": "no_amounts", "score": 0.0}

        est_score = 0.0
        est_dev = 0.0
        has_est = estimated_value is not None and float(estimated_value) > 0
        if has_est:
            est = float(estimated_value)
            est_dev = max(abs(a - est) / est for a in target_amounts)
            if est_dev <= 0.25:
                est_score = (est_dev / 0.25) * 20.0
            else:
                est_score = min(20.0 + ((est_dev - 0.25) / 0.75) * 80.0, 100.0)

        pop_amounts = [float(b["bid_amount"]) for b in historical_bids
                       if b.get("bid_amount") is not None]
        if len(pop_amounts) < 2:
            if has_est:
                return round(est_score, 2), {
                    "method": "estimated_value_deviation",
                    "estimated_value": float(estimated_value),
                    "max_relative_deviation": round(est_dev, 4),
                    "score": round(est_score, 2),
                }
            return 0.0, {"method": "insufficient_data", "score": 0.0}

        # ── IsolationForest path ─────────────────────────────────────────
        if len(pop_amounts) >= 6:
            X_pop = np.array(pop_amounts).reshape(-1, 1)
            clf = IsolationForest(
                contamination=self.contamination,
                random_state=42,
                n_estimators=100,
            )
            clf.fit(X_pop)

            X_target = np.array(target_amounts).reshape(-1, 1)
            # decision_function: negative = outlier, 0 = boundary, positive = inlier
            raw_scores = clf.decision_function(X_target)
            # Invert: outlier → high value.  Clamp to [-0.5, 0.5] then scale.
            worst_raw = float(min(raw_scores))          # most-negative = worst outlier
            # Map [-0.5, 0] → [100, 0], clamp outside that range
            if_score = float(np.clip(-worst_raw / 0.5 * 100, 0.0, 100.0))
            sub_score = max(if_score, est_score)

            return round(sub_score, 2), {
                "method":       "isolation_forest",
                "n_population": len(pop_amounts),
                "n_target_bids": len(target_amounts),
                "worst_decision_value": round(worst_raw, 4),
                "estimated_value_deviation": round(est_dev, 4) if has_est else None,
                "score":        round(sub_score, 2),
            }

        # ── z-score fallback ─────────────────────────────────────────────
        z_score = self._zscore_fallback(target_amounts, pop_amounts)
        sub_score = max(z_score, est_score)
        return round(sub_score, 2), {
            "method":       "zscore_fallback",
            "n_population": len(pop_amounts),
            "estimated_value_deviation": round(est_dev, 4) if has_est else None,
            "score":        round(sub_score, 2),
        }


# ---------------------------------------------------------------------------
# 2. Repeated Winner Detector
# ---------------------------------------------------------------------------

class RepeatedWinnerDetector:
    """
    Flags vendors with suspiciously high win rates in a given department.

    Algorithm
    ---------
    Look at the last REPEATED_WINNER_WINDOW tenders awarded in the same
    department.  Compute the fraction won by the current tender's winner.

        win_rate = wins_by_vendor / total_awarded_in_department

    Map to 0-100:
        0%  → 0
        50% → 75   (exponential — 1 in 2 is already very suspicious)
        100% → 100

    Score formula: min(win_rate^0.6 * 100, 100)
    This gives 0 → 0, 0.5 → 66, 0.9 → 94, 1.0 → 100.
    """

    def __init__(self) -> None:
        self.window: int = settings.REPEATED_WINNER_WINDOW

    def score(
        self,
        winning_vendor_id: Optional[int],
        department: Optional[str],
        win_history: list[dict[str, Any]],
    ) -> tuple[float, dict[str, Any]]:
        """
        Parameters
        ----------
        winning_vendor_id : vendor_id of the winner on this tender (or None)
        department : department string of this tender
        win_history : list of WinHistoryEntry dicts for recent awards in
                      the SAME department, newest-first, up to window size.
                      Each entry: {tender_id, winning_vendor_id, department}

        Returns
        -------
        (sub_score, detail_dict)
        """
        if not winning_vendor_id or not department:
            return 0.0, {"reason": "no_winner_or_department", "score": 0.0}

        # Slice to window
        window_history = win_history[: self.window]
        total = len(window_history)
        if total == 0:
            return 0.0, {"reason": "no_history", "score": 0.0}

        vendor_wins = sum(
            1 for h in window_history
            if h.get("winning_vendor_id") == winning_vendor_id
        )
        win_rate = vendor_wins / total
        sub_score = float(min(win_rate ** 0.6 * 100, 100.0))

        return sub_score, {
            "winning_vendor_id":    winning_vendor_id,
            "department":           department,
            "vendor_wins":          vendor_wins,
            "window_total_awards":  total,
            "win_rate":             round(win_rate, 4),
            "score":                round(sub_score, 2),
        }


# ---------------------------------------------------------------------------
# 3. Vendor Relationship Detector
# ---------------------------------------------------------------------------

class VendorRelationshipDetector:
    """
    Flags tenders where bidders are known to be connected via VendorRelationship.

    Algorithm
    ---------
    For every (vendor_a, vendor_b) pair among the tender's bidders, check
    whether a VendorRelationship record exists.

    Sub-score = min(sum_of_pair_contributions, 100)

    Each connected pair contributes:
        pair_score = confidence_score * WEIGHT[relationship_type]

    Weights (higher = more suspicious):
        shared_bank_account : 35
        shared_director     : 30
        shared_address      : 25
        co_bid_history      : 20

    So a single pair with confidence=1.0 and shared_bank_account gives 35 points.
    Two such pairs give 70.  Three gives 100 (capped).
    """

    # Points per relationship type (before multiplying by confidence)
    TYPE_WEIGHTS: dict[str, float] = {
        "shared_bank_account": 35.0,
        "shared_director":     30.0,
        "shared_address":      25.0,
        "co_bid_history":      20.0,
    }

    def score(
        self,
        bidder_vendor_ids: list[int],
        relationships: list[dict[str, Any]],
    ) -> tuple[float, dict[str, Any]]:
        """
        Parameters
        ----------
        bidder_vendor_ids : list of vendor_id for every bidder on this tender
        relationships : list of RelationshipDict — ALL VendorRelationship rows
                        for any vendor in bidder_vendor_ids.
                        Each: {vendor_a_id, vendor_b_id,
                               relationship_type, confidence_score}

        Returns
        -------
        (sub_score, detail_dict)
        """
        if len(bidder_vendor_ids) < 2:
            return 0.0, {"reason": "fewer_than_2_bidders", "score": 0.0}

        bidder_set = set(bidder_vendor_ids)
        connected_pairs: list[dict[str, Any]] = []
        total_contribution = 0.0

        for rel in relationships:
            a = rel.get("vendor_a_id")
            b = rel.get("vendor_b_id")
            # Only count relationships where BOTH parties are bidding here
            if a not in bidder_set or b not in bidder_set:
                continue

            rtype      = rel.get("relationship_type", "")
            confidence = float(rel.get("confidence_score", 1.0))
            weight     = self.TYPE_WEIGHTS.get(rtype, 10.0)
            contribution = confidence * weight

            connected_pairs.append({
                "vendor_a_id":       a,
                "vendor_b_id":       b,
                "relationship_type": rtype,
                "confidence_score":  confidence,
                "contribution":      round(contribution, 2),
            })
            total_contribution += contribution

        sub_score = float(min(total_contribution, 100.0))

        return sub_score, {
            "n_bidders":       len(bidder_vendor_ids),
            "n_connected_pairs": len(connected_pairs),
            "connected_pairs": connected_pairs,
            "score":           round(sub_score, 2),
        }


# ---------------------------------------------------------------------------
# Module-level singletons
# ---------------------------------------------------------------------------

price_detector    = PriceAnomalyDetector()
winner_detector   = RepeatedWinnerDetector()
relation_detector = VendorRelationshipDetector()

from app.services.detectors.rigging import (  # noqa: E402
    rotation_detector,
    cover_detector,
    complementary_detector,
    BidRotationDetector,
    CoverBiddingDetector,
    ComplementaryBiddingDetector,
)
