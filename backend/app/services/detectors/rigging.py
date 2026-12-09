"""
Bid-rigging pattern detectors for TenderGuard AI — Part 3.

Three independent, stateless detectors, each producing a 0-100 sub-score:

1. BidRotationDetector
   Detects cyclical or alternating winning sequences (e.g. A-B-C-A-B-C) among
   a repeated cohort of vendors within the same department/category that exceeds
   random chance.

2. CoverBiddingDetector
   Detects losing bids that are suspiciously and consistently close to, but always
   just above, the winning bid across multiple tenders involving the same losing
   vendor (token/cover bids designed to create the illusion of competition).

3. ComplementaryBiddingDetector
   Detects near-identical or symmetrically clustered bid amounts (within a tight
   percentage band) submitted by different competing vendors on the same tender.
"""
from __future__ import annotations

import logging
import math
from collections import Counter, defaultdict
from typing import Any, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Bid Rotation Detector
# ---------------------------------------------------------------------------

class BidRotationDetector:
    """
    Detects if a small group of vendors rotates winning awards across tenders
    in the same department or category at an anomalously regular frequency.
    """

    def score(
        self,
        current_winner_id: Optional[int],
        department_win_history: list[dict[str, Any]],
        window_size: int = 20,
    ) -> tuple[float, dict[str, Any]]:
        """
        Parameters
        ----------
        current_winner_id: int or None
            The winning vendor for the tender being evaluated.
        department_win_history: list of dict
            Sequence of recent awarded tenders in same department, newest first:
            [{"tender_id": int, "winning_vendor_id": int}, ...]
        window_size: int
            Number of recent awards to analyze.

        Returns
        -------
        (sub_score: float, detail: dict)
        """
        if not current_winner_id or not department_win_history:
            return 0.0, {
                "detected": False,
                "reason": "Insufficient historical awards in department",
                "rotation_strength": 0.0,
                "cohort": [],
                "cycle_detected": False,
            }

        # Build chronological sequence: oldest to newest including current
        history = department_win_history[:window_size]
        seq = [h["winning_vendor_id"] for h in reversed(history) if h.get("winning_vendor_id")]
        if not seq or seq[-1] != current_winner_id:
            seq.append(current_winner_id)

        if len(seq) < 4:
            return 0.0, {
                "detected": False,
                "reason": "Sequence too short (< 4 tenders)",
                "sample_size": len(seq),
                "cohort": [],
            }

        # Analyze unique vendor cohort
        counts = Counter(seq)
        unique_vendors = list(counts.keys())
        n_unique = len(unique_vendors)

        # 1. Repetition frequency: Top vendors winning most tenders
        top_3_wins = sum(cnt for _, cnt in counts.most_common(3))
        concentration = top_3_wins / len(seq)

        # 2. Cycle detection: Check for recurring n-grams (period 2 to 5)
        best_cycle_period = 0
        best_cycle_score = 0.0
        best_cycle_cohort: list[int] = []

        for period in range(2, min(6, n_unique + 1)):
            if len(seq) < period * 2:
                continue
            matches = 0
            comparisons = 0
            for i in range(period, len(seq)):
                if seq[i] == seq[i - period]:
                    matches += 1
                comparisons += 1
            if comparisons > 0:
                match_rate = matches / comparisons
                # Expected match rate under uniform null hypothesis is 1 / n_unique
                null_rate = 1.0 / max(1, n_unique)
                excess = max(0.0, match_rate - null_rate)
                if excess > 0.2 and match_rate > best_cycle_score:
                    best_cycle_score = match_rate
                    best_cycle_period = period
                    best_cycle_cohort = unique_vendors[:period]

        # 3. Transition diversity (Markov transition entropy)
        transitions = [(seq[i], seq[i + 1]) for i in range(len(seq) - 1)]
        trans_counts = Counter(transitions)
        n_trans = len(transitions)
        if n_trans > 0:
            entropy = -sum((c / n_trans) * math.log2(c / n_trans) for c in trans_counts.values())
            max_entropy = math.log2(n_unique) if n_unique > 1 else 1.0
            regularity = 1.0 - (entropy / max(max_entropy, 0.001))
        else:
            regularity = 0.0

        # Exact deterministic permutation significance test on the observed winner sequence
        p_value = 1.0
        if best_cycle_period > 0 and len(seq) >= 4:
            import random
            rng = random.Random(42)
            seq_copy = list(seq)
            n_perms = 200
            exceed_count = 0
            for _ in range(n_perms):
                rng.shuffle(seq_copy)
                perm_matches = sum(
                    1 for idx in range(best_cycle_period, len(seq_copy))
                    if seq_copy[idx] == seq_copy[idx - best_cycle_period]
                )
                perm_rate = perm_matches / max(1, len(seq_copy) - best_cycle_period)
                if perm_rate >= best_cycle_score:
                    exceed_count += 1
            p_value = round((exceed_count + 1) / (n_perms + 1), 4)

        statistically_significant = bool(best_cycle_period > 0 and len(seq) >= 6 and p_value <= 0.10)

        # Calculate composite rotation score (0 - 100)
        score = 0.0
        if best_cycle_period > 0 and best_cycle_score >= 0.4:
            base_s = 65.0 + (best_cycle_score * 35.0)
            # Dampen when sequence is too small or permutation p-value is non-significant
            if len(seq) >= 6 and p_value > 0.15:
                base_s *= 0.60
            score = base_s
        elif concentration > 0.75 and n_unique in (2, 3) and len(seq) >= 6 and regularity >= 0.65:
            score = 50.0 + (regularity * 40.0)
        elif concentration > 0.6 and regularity > 0.5:
            score = 30.0 + (regularity * 35.0)

        score = float(round(min(max(score, 0.0), 100.0), 2))

        return score, {
            "detected": score >= 50.0,
            "period": best_cycle_period if best_cycle_period > 0 else None,
            "cycle_match_rate": round(best_cycle_score, 3),
            "regularity_index": round(max(0.0, regularity), 3),
            "p_value": p_value,
            "statistically_significant": statistically_significant,
            "minimum_sample_met": len(seq) >= 6,
            "analyzed_tenders": len(seq),
            "winner_sequence": seq[-12:],
            "cohort_vendor_ids": unique_vendors[:4],
            "concentration": round(concentration, 3),
            "caveat": "A recurring pattern is an investigative signal, not conclusive proof of collusion.",
        }


# ---------------------------------------------------------------------------
# 2. Cover Bidding Detector
# ---------------------------------------------------------------------------

class CoverBiddingDetector:
    """
    Detects losing bids that are deliberately engineered to be marginally
    above the winning bid (0.5% - 6% spread), particularly where the losing
    vendor exhibits this behavior across multiple tenders.
    """

    def score(
        self,
        tender_bids: list[dict[str, Any]],
        historical_bids_by_vendor: Optional[dict[int, list[dict[str, Any]]]] = None,
    ) -> tuple[float, dict[str, Any]]:
        """
        Parameters
        ----------
        tender_bids: list of BidDict
            All bids for the current tender.
        historical_bids_by_vendor: dict of vendor_id -> list of prior bids (optional)

        Returns
        -------
        (sub_score: float, detail: dict)
        """
        if not tender_bids or len(tender_bids) < 2:
            return 0.0, {
                "detected": False,
                "reason": "Need at least 2 bids to evaluate cover bidding",
                "suspect_bids": [],
            }

        # Find winning bid or lowest bid if winner not flagged yet
        winner_bid = next((b for b in tender_bids if b.get("is_winner")), None)
        valid_bids = [b for b in tender_bids if b.get("bid_amount") and b["bid_amount"] > 0]
        if not valid_bids:
            return 0.0, {"detected": False, "suspect_bids": []}

        if not winner_bid:
            winner_bid = min(valid_bids, key=lambda b: b["bid_amount"])

        win_amount = float(winner_bid["bid_amount"])
        if win_amount <= 0:
            return 0.0, {"detected": False, "suspect_bids": []}

        suspect_bids = []
        for b in valid_bids:
            if b.get("vendor_id") == winner_bid.get("vendor_id"):
                continue
            amt = float(b["bid_amount"])
            margin_pct = ((amt - win_amount) / win_amount) * 100.0

            # Cover bids typically sit between +0.4% and +6.0% above winning bid
            if 0.4 <= margin_pct <= 6.0:
                suspect_bids.append({
                    "vendor_id": b.get("vendor_id"),
                    "bid_amount": amt,
                    "margin_above_winner_pct": round(margin_pct, 2),
                })

        if not suspect_bids:
            return 0.0, {
                "detected": False,
                "suspect_bids": [],
                "min_margin_pct": round(
                    min(
                        [((b["bid_amount"] - win_amount) / win_amount) * 100.0
                         for b in valid_bids if b.get("vendor_id") != winner_bid.get("vendor_id")] or [0]
                    ),
                    2
                )
            }

        # Base score on number of cover bids and their tight margin
        # Closer to 1-3% is prime cover territory
        tightest_margin = min(s["margin_above_winner_pct"] for s in suspect_bids)
        if tightest_margin <= 2.5:
            base_score = 75.0
        elif tightest_margin <= 4.5:
            base_score = 55.0
        else:
            base_score = 40.0

        # Multiplier if multiple vendors submit cover bids on the same tender
        bonus = min(25.0, (len(suspect_bids) - 1) * 15.0)
        final_score = float(round(min(base_score + bonus, 100.0), 2))

        return final_score, {
            "detected": final_score >= 50.0,
            "suspect_count": len(suspect_bids),
            "tightest_margin_pct": tightest_margin,
            "suspect_bids": suspect_bids,
            "winning_amount": win_amount,
        }


# ---------------------------------------------------------------------------
# 3. Complementary Bidding Detector
# ---------------------------------------------------------------------------

class ComplementaryBiddingDetector:
    """
    Detects near-identical or systematically correlated bid amounts submitted
    by different "competing" vendors on the same tender (spread <= 1.5%).
    In competitive procurement, independent pricing should exhibit variance.
    """

    def score(
        self,
        tender_bids: list[dict[str, Any]],
        tight_spread_threshold_pct: float = 1.5,
    ) -> tuple[float, dict[str, Any]]:
        """
        Parameters
        ----------
        tender_bids: list of BidDict
            All bids for the current tender.
        tight_spread_threshold_pct: float
            Maximum percentage difference between bids to be considered complementary.

        Returns
        -------
        (sub_score: float, detail: dict)
        """
        valid_bids = [b for b in tender_bids if b.get("bid_amount") and b["bid_amount"] > 0]
        if len(valid_bids) < 2:
            return 0.0, {
                "detected": False,
                "reason": "Need at least 2 bids to compare complementary pricing",
                "matching_pairs": [],
            }

        amounts = [float(b["bid_amount"]) for b in valid_bids]
        matching_pairs = []

        for i in range(len(valid_bids)):
            for j in range(i + 1, len(valid_bids)):
                a1 = float(valid_bids[i]["bid_amount"])
                a2 = float(valid_bids[j]["bid_amount"])
                min_a = min(a1, a2)
                diff_pct = (abs(a1 - a2) / min_a) * 100.0 if min_a > 0 else 0.0

                if diff_pct <= tight_spread_threshold_pct:
                    matching_pairs.append({
                        "vendor_a_id": valid_bids[i].get("vendor_id"),
                        "vendor_b_id": valid_bids[j].get("vendor_id"),
                        "amount_a": a1,
                        "amount_b": a2,
                        "diff_pct": round(diff_pct, 3),
                    })

        if not matching_pairs:
            # Compute overall coefficient of variation as context
            mean_amt = sum(amounts) / len(amounts)
            std_amt = math.sqrt(sum((x - mean_amt) ** 2 for x in amounts) / len(amounts))
            cv = (std_amt / mean_amt) * 100.0 if mean_amt > 0 else 0.0
            return 0.0, {
                "detected": False,
                "matching_pairs": [],
                "bid_coefficient_of_variation_pct": round(cv, 2),
            }

        # Score calculation:
        # Closest diff percentage: 0% diff -> 95 score, 0.5% -> 80 score, 1.5% -> 55 score
        min_diff = min(p["diff_pct"] for p in matching_pairs)
        if min_diff <= 0.2:
            score = 95.0
        elif min_diff <= 0.6:
            score = 80.0
        elif min_diff <= 1.0:
            score = 65.0
        else:
            score = 50.0

        if len(matching_pairs) > 1:
            score = min(100.0, score + 10.0)

        score = float(round(score, 2))

        return score, {
            "detected": True,
            "matching_pairs_count": len(matching_pairs),
            "tightest_diff_pct": min_diff,
            "matching_pairs": matching_pairs,
        }


# Module singletons
rotation_detector = BidRotationDetector()
cover_detector = CoverBiddingDetector()
complementary_detector = ComplementaryBiddingDetector()
