"""
Unit tests for Bid-Rigging Pattern Detectors (Rotation, Cover, Complementary) & edge cases.
"""
from app.services.detectors.rigging import (
    BidRotationDetector,
    ComplementaryBiddingDetector,
    CoverBiddingDetector,
)


def test_bid_rotation_detector_cyclical():
    detector = BidRotationDetector()
    history = [
        {"tender_id": 10, "winning_vendor_id": 1},
        {"tender_id": 9,  "winning_vendor_id": 2},
        {"tender_id": 8,  "winning_vendor_id": 3},
        {"tender_id": 7,  "winning_vendor_id": 1},
        {"tender_id": 6,  "winning_vendor_id": 2},
        {"tender_id": 5,  "winning_vendor_id": 3},
    ]
    score, detail = detector.score(current_winner_id=1, department_win_history=history)
    assert score > 30.0
    assert detail["period"] == 3


def test_bid_rotation_insufficient_history():
    detector = BidRotationDetector()
    score, _ = detector.score(current_winner_id=1, department_win_history=[{"tender_id": 1, "winning_vendor_id": 1}])
    assert score == 0.0


def test_cover_bidding_detector():
    detector = CoverBiddingDetector()
    bids = [
        {"vendor_id": 1, "bid_amount": 100_000, "is_winner": True},
        {"vendor_id": 2, "bid_amount": 101_500, "is_winner": False},
        {"vendor_id": 3, "bid_amount": 102_000, "is_winner": False},
        {"vendor_id": 4, "bid_amount": 120_000, "is_winner": False},
    ]
    score, detail = detector.score(bids)
    assert score >= 50.0
    assert detail["suspect_count"] == 2


def test_cover_bidding_healthy_spread_and_single_bid():
    detector = CoverBiddingDetector()
    assert detector.score([{"vendor_id": 1, "bid_amount": 100_000, "is_winner": True}])[0] == 0.0
    healthy = [
        {"vendor_id": 1, "bid_amount": 100_000, "is_winner": True},
        {"vendor_id": 2, "bid_amount": 115_000, "is_winner": False},
        {"vendor_id": 3, "bid_amount": 125_000, "is_winner": False},
    ]
    score, _ = detector.score(healthy)
    assert score == 0.0


def test_complementary_bidding_detector():
    detector = ComplementaryBiddingDetector()
    bids = [
        {"vendor_id": 1, "bid_amount": 500_000, "is_winner": True},
        {"vendor_id": 2, "bid_amount": 501_000, "is_winner": False},
        {"vendor_id": 3, "bid_amount": 502_500, "is_winner": False},
    ]
    score, detail = detector.score(bids)
    assert score >= 50.0
    assert detail["matching_pairs_count"] >= 2


def test_complementary_bidding_single_bid_returns_zero():
    detector = ComplementaryBiddingDetector()
    score, _ = detector.score([{"vendor_id": 1, "bid_amount": 500_000, "is_winner": True}])
    assert score == 0.0
