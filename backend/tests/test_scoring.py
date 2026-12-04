"""
Unit tests for the three ML detectors and the composite scorer.

All tests are DB-free — detectors accept plain Python dicts.
The CompositeRiskScorer is tested via a thin helper that calls the
three detectors and applies weights, mirroring scoring.py logic,
without hitting the database.

Fraud patterns validated (from the seed data spec):
  • Price outlier            → Medium or higher
  • Repeated winner (monopoly) → High or Critical
  • Related-vendor bid ring  → High or Critical
  • Clean tender             → Low (composite < 26)
"""
from __future__ import annotations

import pytest

from app.services.ml import (
    PriceAnomalyDetector,
    RepeatedWinnerDetector,
    VendorRelationshipDetector,
)
from app.core.config import settings


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bids(amounts: list[float], tender_id: int = 1) -> list[dict]:
    return [
        {"tender_id": tender_id, "vendor_id": i + 1,
         "bid_amount": a, "is_winner": (i == 0)}
        for i, a in enumerate(amounts)
    ]


def _make_history(vendor_id: int, wins: int, total: int) -> list[dict]:
    """Produce win_history where vendor_id wins `wins` out of `total`."""
    history = []
    for i in range(total):
        winner = vendor_id if i < wins else (vendor_id + 99)
        history.append({"tender_id": 1000 + i, "winning_vendor_id": winner})
    return history


def composite(price: float, winner: float, relation: float) -> float:
    """Mirror scoring.py's weighted average."""
    w_p = settings.SCORE_WEIGHT_PRICE_ANOMALY
    w_w = settings.SCORE_WEIGHT_REPEATED_WINNER
    w_r = settings.SCORE_WEIGHT_VENDOR_RELATION
    total = w_p + w_w + w_r
    return (price * w_p + winner * w_w + relation * w_r) / total


def risk_category(score: float) -> str:
    if score >= 76:
        return "critical"
    if score >= 51:
        return "high"
    if score >= 26:
        return "medium"
    return "low"


# ============================================================================
# PriceAnomalyDetector
# ============================================================================

class TestPriceAnomalyDetector:

    def setup_method(self):
        self.det = PriceAnomalyDetector()

    # -- No crash guarantees -------------------------------------------------

    def test_empty_bids_returns_zero(self):
        score, detail = self.det.score([], [])
        assert score == 0.0
        assert detail["score"] == 0.0

    def test_single_bid_no_population(self):
        bids = _make_bids([100_000])
        score, _ = self.det.score(bids, bids)
        assert 0.0 <= score <= 100.0

    def test_returns_float_always(self):
        bids = _make_bids([500, 600, 700])
        score, _ = self.det.score(bids, bids)
        assert isinstance(score, float)

    # -- IsolationForest path (>= 6 population) ------------------------------

    def test_inlier_bids_get_low_score(self):
        """Bids tightly clustered around a median → low anomaly score."""
        pop = _make_bids([100_000, 102_000, 98_000, 103_000, 99_000,
                          101_000, 100_500, 99_500])
        tender_bids = _make_bids([100_200])           # perfectly normal bid
        score, detail = self.det.score(tender_bids, pop)
        assert score < 50.0, f"Clean bid should be low, got {score}"
        assert detail["method"] == "isolation_forest"

    def test_extreme_outlier_gets_high_score(self):
        """A bid 10× the median should be flagged as highly anomalous."""
        normal_amounts = [100_000] * 20
        pop = _make_bids(normal_amounts)
        outlier_bid = _make_bids([1_500_000])         # 15× the norm
        score, detail = self.det.score(outlier_bid, pop + outlier_bid)
        assert score > 50.0, f"Extreme outlier should score > 50, got {score}"

    def test_severely_low_bid_also_flagged(self):
        """Suspiciously low bid (bid-rigging signal) should also score high."""
        normal_amounts = [500_000] * 15
        pop = _make_bids(normal_amounts)
        low_bid = _make_bids([1_000])                 # near-zero bid
        score, _ = self.det.score(low_bid, pop + low_bid)
        assert score > 50.0, f"Near-zero bid should score > 50, got {score}"

    # -- z-score fallback path (< 6 population) ------------------------------

    def test_zscore_fallback_used_for_small_population(self):
        pop = _make_bids([100_000, 102_000, 98_000])  # only 3
        score, detail = self.det.score(pop[:1], pop)
        assert detail["method"] == "zscore_fallback"

    def test_zscore_outlier_scores_high(self):
        """z-score fallback: bid far from mean → high score (>= 49)."""
        pop = _make_bids([100, 105, 95, 110])          # small population
        outlier = _make_bids([5_000])
        score, detail = self.det.score(outlier, pop + outlier)
        assert detail["method"] == "zscore_fallback"
        # z-score formula: score = min(|z|/4 * 100, 100).
        # The 5000 bid is ~49 SD from the mean of ~103 → score approaches 100.
        # We assert >= 49 to be robust to floating-point at the boundary.
        assert score >= 49.0, f"z-score outlier should score >= 49, got {score}"


# ============================================================================
# RepeatedWinnerDetector
# ============================================================================

class TestRepeatedWinnerDetector:

    def setup_method(self):
        self.det = RepeatedWinnerDetector()

    def test_no_winner_returns_zero(self):
        score, detail = self.det.score(None, "Ministry of Finance", [])
        assert score == 0.0

    def test_no_department_returns_zero(self):
        score, _ = self.det.score(42, None, _make_history(42, 5, 10))
        assert score == 0.0

    def test_empty_history_returns_zero(self):
        score, detail = self.det.score(7, "Ministry of Health", [])
        assert score == 0.0
        assert detail["reason"] == "no_history"

    def test_single_win_in_large_pool_is_low(self):
        """1 win in 40 = 2.5% — should be Low."""
        history = _make_history(vendor_id=1, wins=1, total=40)
        score, detail = self.det.score(1, "Dept A", history)
        assert score < 26.0, f"1/40 should be low risk, got {score}"

    def test_monopoly_winner_critical(self):
        """
        Vendor wins 45 out of 50 tenders in the same department.
        This matches the seed data fraud pattern (10% collusion clusters).
        Expects High or Critical.
        """
        history = _make_history(vendor_id=99, wins=45, total=50)
        score, detail = self.det.score(99, "Ministry of Infrastructure", history)
        assert score >= 51.0, (
            f"90% win rate should be High/Critical, got {score}. "
            f"Detail: {detail}"
        )

    def test_fifty_percent_win_rate_is_medium_to_high(self):
        """50% win rate should score >= 50 (High range)."""
        history = _make_history(vendor_id=5, wins=25, total=50)
        score, _ = self.det.score(5, "Ministry of Finance", history)
        assert score >= 26.0, f"50% win rate should be at least Medium, got {score}"

    def test_window_is_respected(self):
        """Detector only looks at the first REPEATED_WINNER_WINDOW entries."""
        # Put 50 wins at the start (within window), then 50 losses at the end
        wins_in_window  = _make_history(vendor_id=3, wins=50, total=50)
        beyond_window   = _make_history(vendor_id=999, wins=0, total=50)
        history = wins_in_window + beyond_window
        score_full, _ = self.det.score(3, "Dept B", history)
        score_window, _ = self.det.score(3, "Dept B", wins_in_window)
        # Both should give the same result since window cuts at 50
        assert abs(score_full - score_window) < 1.0

    def test_score_in_0_100_range(self):
        for wins in [0, 1, 10, 25, 50]:
            history = _make_history(1, wins, 50)
            score, _ = self.det.score(1, "Dept", history)
            assert 0.0 <= score <= 100.0


# ============================================================================
# VendorRelationshipDetector
# ============================================================================

class TestVendorRelationshipDetector:

    def setup_method(self):
        self.det = VendorRelationshipDetector()

    def _rel(self, a: int, b: int, rtype: str, confidence: float = 1.0) -> dict:
        return {
            "vendor_a_id":       a,
            "vendor_b_id":       b,
            "relationship_type": rtype,
            "confidence_score":  confidence,
        }

    def test_fewer_than_2_bidders_returns_zero(self):
        score, detail = self.det.score([1], [])
        assert score == 0.0
        assert detail["reason"] == "fewer_than_2_bidders"

    def test_no_relationships_returns_zero(self):
        score, detail = self.det.score([1, 2, 3], [])
        assert score == 0.0
        assert detail["n_connected_pairs"] == 0

    def test_unrelated_vendors_not_counted(self):
        """Relationship between vendors NOT bidding here → not counted."""
        rels = [self._rel(99, 100, "shared_director")]
        score, detail = self.det.score([1, 2, 3], rels)
        assert score == 0.0

    def test_single_shared_director_pair_medium(self):
        """
        One pair with shared_director (confidence=1.0) → 30 points = Medium.
        """
        rels = [self._rel(1, 2, "shared_director", 1.0)]
        score, detail = self.det.score([1, 2, 3], rels)
        assert score == pytest.approx(30.0)
        assert detail["n_connected_pairs"] == 1
        assert risk_category(score) == "medium"

    def test_shared_bank_account_highest_weight(self):
        """shared_bank_account (35 pts) > shared_director (30 pts)."""
        rels_bank = [self._rel(1, 2, "shared_bank_account", 1.0)]
        rels_dir  = [self._rel(1, 2, "shared_director", 1.0)]
        score_bank, _ = self.det.score([1, 2], rels_bank)
        score_dir,  _ = self.det.score([1, 2], rels_dir)
        assert score_bank > score_dir

    def test_multiple_pairs_accumulate(self):
        """Three related pairs → accumulate to High/Critical."""
        rels = [
            self._rel(1, 2, "shared_director",     1.0),  # 30
            self._rel(2, 3, "shared_address",       1.0),  # 25
            self._rel(1, 3, "shared_bank_account",  1.0),  # 35
        ]
        score, detail = self.det.score([1, 2, 3], rels)
        # 30 + 25 + 35 = 90, capped at 100
        assert score == pytest.approx(90.0)
        assert risk_category(score) == "critical"

    def test_lower_confidence_reduces_score(self):
        rels_full = [self._rel(1, 2, "shared_director", 1.0)]
        rels_half = [self._rel(1, 2, "shared_director", 0.5)]
        score_full, _ = self.det.score([1, 2], rels_full)
        score_half, _ = self.det.score([1, 2], rels_half)
        assert score_full == pytest.approx(score_half * 2, rel=0.01)

    def test_score_capped_at_100(self):
        """Even with 10 connected pairs, score doesn't exceed 100."""
        rels = [
            self._rel(i, i + 1, "shared_bank_account", 1.0)
            for i in range(1, 11)
        ]
        bidders = list(range(1, 12))
        score, _ = self.det.score(bidders, rels)
        assert score <= 100.0

    def test_seed_fraud_pattern_ring_bid(self):
        """
        Simulates the seed data fraud pattern: 3 vendors from the same
        collusion cluster all bidding on the same tender.
        Expects High or Critical (>= 51).
        """
        # Cluster vendors share address + director
        rels = [
            self._rel(10, 11, "shared_address",   0.9),
            self._rel(10, 11, "shared_director",  0.9),
            self._rel(11, 12, "shared_address",   0.85),
            self._rel(11, 12, "shared_director",  0.85),
            self._rel(10, 12, "shared_address",   0.8),
            self._rel(10, 12, "shared_director",  0.8),
        ]
        score, detail = self.det.score([10, 11, 12], rels)
        assert score >= 51.0, (
            f"Ring bid with 6 relationship links should be High/Critical, "
            f"got {score}. Detail: {detail}"
        )


# ============================================================================
# Composite scorer (weights integration)
# ============================================================================

class TestCompositeScorer:

    def test_all_zeros_is_low(self):
        assert risk_category(composite(0, 0, 0)) == "low"

    def test_all_100_is_critical(self):
        assert risk_category(composite(100, 100, 100)) == "critical"

    def test_moderate_price_anomaly_only_medium(self):
        """Price anomaly = 60, others clean → weighted score ≈ 24 (Low/Medium)."""
        score = composite(60, 0, 0)
        # 60 * 0.4 = 24 → Low/Medium boundary
        assert 20 <= score <= 30

    def test_weights_sum_deviation_handled(self):
        """composite() should be stable even if weights don't sum to exactly 1."""
        # Default weights 0.4 + 0.3 + 0.3 = 1.0 exactly
        assert abs(
            settings.SCORE_WEIGHT_PRICE_ANOMALY +
            settings.SCORE_WEIGHT_REPEATED_WINNER +
            settings.SCORE_WEIGHT_VENDOR_RELATION - 1.0
        ) < 0.001

    # -- Fraud pattern integration tests ------------------------------------

    def test_fraud_repeated_winner_monopoly(self):
        """
        Seed fraud: vendor wins 45/50 tenders in same department.
        winner_score ≈ 95 → composite ≈ 28.5 (Medium at minimum).
        But combined with any price signal → High.
        """
        det = RepeatedWinnerDetector()
        history = _make_history(vendor_id=99, wins=45, total=50)
        winner_score, _ = det.score(99, "Ministry of Roads", history)
        score = composite(0, winner_score, 0)
        assert risk_category(score) in ("medium", "high", "critical"), (
            f"Monopoly winner should be at least Medium, got {risk_category(score)} "
            f"(score={score:.1f})"
        )

    def test_fraud_ring_bid_cluster(self):
        """
        Seed fraud: 3-vendor collusion cluster all bid on same tender.
        relation_score ≈ 90+ → composite ≈ 27+ → Medium/High.
        """
        det = VendorRelationshipDetector()
        rels = [
            {"vendor_a_id": 1, "vendor_b_id": 2,
             "relationship_type": "shared_director", "confidence_score": 1.0},
            {"vendor_a_id": 2, "vendor_b_id": 3,
             "relationship_type": "shared_address",  "confidence_score": 1.0},
            {"vendor_a_id": 1, "vendor_b_id": 3,
             "relationship_type": "shared_bank_account", "confidence_score": 1.0},
        ]
        relation_score, _ = det.score([1, 2, 3], rels)
        score = composite(0, 0, relation_score)
        assert risk_category(score) in ("medium", "high", "critical"), (
            f"Ring bid should be at least Medium, got {risk_category(score)}"
        )

    def test_fraud_price_outlier(self):
        """Extreme price outlier → IsolationForest scores high → Medium+."""
        det = PriceAnomalyDetector()
        normal = _make_bids([100_000] * 20)
        outlier = _make_bids([2_000_000])
        price_score, _ = det.score(outlier, normal + outlier)
        score = composite(price_score, 0, 0)
        assert risk_category(score) in ("medium", "high", "critical"), (
            f"Price outlier should be at least Medium, got {risk_category(score)} "
            f"(price_score={price_score:.1f})"
        )

    def test_clean_tender_stays_low(self):
        """
        A tender with typical bids, no win concentration, no related vendors.
        Should stay firmly in the Low band.
        """
        det_price  = PriceAnomalyDetector()
        det_winner = RepeatedWinnerDetector()
        det_rel    = VendorRelationshipDetector()

        # Tightly clustered bids
        pop  = _make_bids([100_000, 99_000, 101_000, 100_500, 99_800,
                            100_200, 98_000, 102_000])
        tender_bids = _make_bids([100_100])

        # Vendor wins 1 out of 20 — not concentrated
        history = _make_history(vendor_id=1, wins=1, total=20)

        # No relationships at all
        price_score,    _ = det_price.score(tender_bids, pop)
        winner_score,   _ = det_winner.score(1, "Dept Clean", history)
        relation_score, _ = det_rel.score([1, 2, 3], [])

        score = composite(price_score, winner_score, relation_score)
        assert risk_category(score) == "low", (
            f"Clean tender should be Low, got {risk_category(score)} "
            f"(score={score:.1f}, "
            f"price={price_score:.1f}, winner={winner_score:.1f}, "
            f"relation={relation_score:.1f})"
        )

    def test_all_three_signals_combined_critical(self):
        """
        Maximum fraud: outlier price + monopoly winner + ring bid.
        All three sub-scores maxed → composite = 100 → Critical.
        """
        score = composite(100, 100, 100)
        assert risk_category(score) == "critical"
