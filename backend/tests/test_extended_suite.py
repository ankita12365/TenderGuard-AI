"""
Integration and unit tests for TenderGuard AI — Rigging Detectors.
Tests BidRotationDetector, CoverBiddingDetector, and ComplementaryBiddingDetector.
"""
from __future__ import annotations

import pytest
from app.services.detectors.rigging import (
    BidRotationDetector,
    CoverBiddingDetector,
    ComplementaryBiddingDetector,
)


# ── Bid Rigging Detectors ──────────────────────────────────────────────────────

def test_bid_rotation_detector_cyclical():
    detector = BidRotationDetector()
    # Repeating cyclical award pattern: V1 -> V2 -> V3 -> V1 -> V2 -> V3
    history = [
        {"tender_id": 101, "winning_vendor_id": 1},
        {"tender_id": 102, "winning_vendor_id": 2},
        {"tender_id": 103, "winning_vendor_id": 3},
        {"tender_id": 104, "winning_vendor_id": 1},
        {"tender_id": 105, "winning_vendor_id": 2},
        {"tender_id": 106, "winning_vendor_id": 3},
    ]
    score, detail = detector.score(current_winner_id=1, department_win_history=history)
    assert score >= 50.0
    assert detail["detected"] is True
    assert detail["regularity_index"] > 0.0


def test_cover_bidding_detector():
    detector = CoverBiddingDetector()
    # Winning bid = $1,000,000. Losing bids at $1,018,000 (1.8% margin)
    bids = [
        {"vendor_id": 1, "bid_amount": 1000000.0, "is_winner": True},
        {"vendor_id": 2, "bid_amount": 1018000.0, "is_winner": False},
        {"vendor_id": 3, "bid_amount": 1025000.0, "is_winner": False},
        {"vendor_id": 4, "bid_amount": 1250000.0, "is_winner": False},
    ]
    score, detail = detector.score(bids)
    assert score >= 50.0
    assert detail["detected"] is True
    assert detail["suspect_count"] == 2
    assert detail["tightest_margin_pct"] == pytest.approx(1.8, 0.1)


def test_complementary_bidding_detector():
    detector = ComplementaryBiddingDetector()
    # Two competing vendors submit virtually identical bids ($1,000,000 and $1,002,000 -> 0.2% diff)
    bids = [
        {"vendor_id": 10, "bid_amount": 1000000.0, "is_winner": True},
        {"vendor_id": 11, "bid_amount": 1002000.0, "is_winner": False},
        {"vendor_id": 12, "bid_amount": 1150000.0, "is_winner": False},
    ]
    score, detail = detector.score(bids)
    assert score >= 75.0
    assert detail["detected"] is True
    assert detail["matching_pairs_count"] >= 1
    assert detail["tightest_diff_pct"] <= 0.3
