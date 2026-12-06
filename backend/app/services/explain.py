"""
Explainability layer for TenderGuard AI risk scores.

Reads the explanation_json blob already stored on a RiskAssessment row and
produces two artefacts:

  1. factor_breakdown  — list of FactorBreakdown objects, one per detector,
                         sorted by contribution (highest first).

  2. summary_sentence  — one plain-English sentence stating what drove the
                         risk rating, with concrete numbers pulled from the
                         detail dicts stored by the detectors.

Both functions are pure Python and run instantly (no ML inference, no DB).
They are called from the GET /tenders/{id}/risk endpoint.

Usage
-----
    from app.services.explain import build_explanation
    result = build_explanation(explanation_json_str, tender_title, department)
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class FactorBreakdown:
    """Contribution of one detector to the composite score."""
    factor:       str          # "price_anomaly" | "repeated_winner" | "vendor_relation"
    label:        str          # Human-readable label for the UI
    sub_score:    float        # 0-100 raw sub-score
    weight:       float        # 0-1 normalised weight
    contribution: float        # sub_score × weight (0-100 scale)
    description:  str          # One-line plain-English explanation of this factor
    is_primary:   bool = False # True for the highest-contributing factor


@dataclass
class ExplanationResult:
    composite_score:  float
    risk_category:    str
    factor_breakdown: list[FactorBreakdown]     # sorted by contribution desc
    summary_sentence: str
    flagged_factors:  list[str]                 # factor names with sub_score >= 50


# ---------------------------------------------------------------------------
# Human-readable labels
# ---------------------------------------------------------------------------

_FACTOR_LABELS: dict[str, str] = {
    "price_anomaly":          "Price Anomaly",
    "repeated_winner":        "Repeated Winner",
    "vendor_relation":        "Vendor Relationships",
    "bid_rotation":           "Bid Rotation",
    "cover_bidding":          "Cover Bidding",
    "complementary_bidding":  "Complementary Bidding",
    "collusion_emergence":    "Collusion Emergence",
}

_RELATIONSHIP_TYPE_LABELS: dict[str, str] = {
    "shared_director":     "shared directors",
    "shared_address":      "shared registered addresses",
    "shared_bank_account": "shared bank accounts",
    "co_bid_history":      "co-bidding history",
}

# ---------------------------------------------------------------------------
# Factor description builders
# (each reads the detail sub-dict stored by the detector)
# ---------------------------------------------------------------------------

def _describe_price_anomaly(detail: dict[str, Any], sub_score: float) -> str:
    if sub_score < 5:
        return "Bid amounts are within the normal range for this category."

    method = detail.get("method", "")
    n_pop  = detail.get("n_population", 0)

    if method == "isolation_forest":
        dv = detail.get("worst_decision_value")
        if dv is not None and dv < -0.2:
            return (
                f"At least one bid amount is a statistical outlier compared to "
                f"{n_pop} historical bids in this category "
                f"(Isolation Forest decision score: {dv:.3f})."
            )
        return (
            f"Mild price anomaly detected among {n_pop} historical bids "
            f"in this category."
        )

    if method == "zscore_fallback":
        return (
            f"Bid amount deviates from the small sample mean "
            f"(z-score method, {n_pop} reference bids)."
        )

    return "Price anomaly detected."


def _describe_repeated_winner(detail: dict[str, Any], sub_score: float) -> str:
    if sub_score < 5:
        dept = detail.get("department") or "this department"
        return f"No unusual win concentration detected in {dept}."

    vendor_wins = detail.get("vendor_wins", 0)
    total       = detail.get("window_total_awards", 0)
    win_rate    = detail.get("win_rate", 0.0)
    dept        = detail.get("department") or "this department"

    pct = round(win_rate * 100, 1)

    if total > 0:
        return (
            f"The winning vendor has won {vendor_wins} of the last {total} "
            f"awarded tenders in {dept} ({pct}% win concentration)."
        )
    return f"Vendor win concentration of {pct}% detected in {dept}."


def _describe_vendor_relation(detail: dict[str, Any], sub_score: float) -> str:
    if sub_score < 5:
        return "No known relationships detected between bidders on this tender."

    n_pairs = detail.get("n_connected_pairs", 0)
    pairs   = detail.get("connected_pairs", [])
    n_bid   = detail.get("n_bidders", 0)

    if n_pairs == 0:
        return "No connected bidder pairs found."

    # Summarise relationship types present
    type_counts: dict[str, int] = {}
    for p in pairs:
        rtype = p.get("relationship_type", "unknown")
        type_counts[rtype] = type_counts.get(rtype, 0) + 1

    type_phrases = []
    for rtype, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        label = _RELATIONSHIP_TYPE_LABELS.get(rtype, rtype.replace("_", " "))
        type_phrases.append(f"{count} pair(s) with {label}")

    types_str = "; ".join(type_phrases)
    return (
        f"{n_pairs} of the {n_bid} bidders are connected: {types_str}."
    )


def _describe_bid_rotation(detail: dict[str, Any], sub_score: float) -> str:
    if sub_score < 10:
        return "No cyclical or rotating winner pattern detected in this department."
    period = detail.get("period")
    cycle = f"{period}-tender cyclical pattern" if period else "alternating winner sequence"
    cohort = len(detail.get("cohort_vendor_ids", []))
    match_rate = int(round(detail.get("cycle_match_rate", 0.0) * 100))
    return f"Rotational bidding detected ({cycle} across {cohort} vendors, match rate {match_rate}%)."


def _describe_cover_bidding(detail: dict[str, Any], sub_score: float) -> str:
    if sub_score < 10:
        return "Competitor losing bids maintain healthy commercial spreads."
    count = detail.get("suspect_count", 0)
    margin = detail.get("tightest_margin_pct", 0.0)
    return f"{count} losing bid(s) placed suspiciously close to winning price (tightest margin: {margin:.1f}%)."


def _describe_complementary_bidding(detail: dict[str, Any], sub_score: float) -> str:
    if sub_score < 10:
        return "Bids show expected competitive pricing dispersion."
    count = detail.get("matching_pairs_count", 0)
    diff = detail.get("tightest_diff_pct", 0.0)
    return f"{count} pair(s) of bids submitted with near-identical pricing ({diff:.2f}% spread)."


def _describe_collusion_emergence(detail: dict[str, Any], sub_score: float) -> str:
    if not detail.get("available", True):
        return detail.get("reason", "Insufficient co-bidding history for emergence analysis.")
    if sub_score < 10:
        return "No accelerating co-bidding frequency detected among participating vendors."
    pairs = detail.get("pairs_evaluated", 0)
    return f"Accelerating co-bidding frequency detected across {pairs} vendor pair(s) (emergence score {sub_score:.1f}/100)."


# ---------------------------------------------------------------------------
# Summary sentence builder
# ---------------------------------------------------------------------------

def _build_summary_sentence(
    composite:      float,
    risk_category:  str,
    factors:        list[FactorBreakdown],
    tender_title:   Optional[str],
    department:     Optional[str],
) -> str:
    """
    Generate a single plain-English sentence explaining the risk rating.

    Template:
      "This tender was flagged <CATEGORY> Risk <intro>."

    The sentence drills into the top 1-2 factors with concrete numbers.
    """
    cat_upper = risk_category.capitalize()

    if risk_category == "insufficient_data":
        return (
            "Insufficient data to compute a reliable risk assessment — "
            "at least 2 submitted bids and core tender metadata are required."
        )

    if composite < 10:
        return (
            f"This tender scored Low Risk ({composite:.0f}/100) — "
            f"no significant statistical anomalies were detected across price, "
            f"vendor win patterns, or bidder relationships."
        )

    # Primary factor (highest contribution)
    primary = factors[0] if factors else None
    secondary = factors[1] if len(factors) > 1 and factors[1].contribution >= 3 else None

    def _phrase_for(factor: FactorBreakdown) -> str:
        fn = factor.factor
        if fn == "price_anomaly":
            return _extract_price_phrase(factor) or factor.description
        if fn == "repeated_winner":
            return _extract_winner_phrase(factor, department) or factor.description
        if fn == "vendor_relation":
            return _extract_relation_phrase(factor) or factor.description
        if fn == "bid_rotation":
            return "cyclical award rotation across recurring vendors"
        if fn == "cover_bidding":
            return "tightly clustered losing bids near the winning amount"
        if fn == "complementary_bidding":
            return "near-identical symmetric pricing across competing bids"
        if fn == "collusion_emergence":
            return "accelerating co-bidding frequency among participants"
        return factor.description

    parts: list[str] = []
    if primary:
        parts.append(_phrase_for(primary))
    if secondary:
        parts.append(_phrase_for(secondary))

    # Join with "and" if two parts
    if len(parts) == 2:
        reasons = f"{parts[0]} and {parts[1]}"
    elif parts:
        reasons = parts[0]
    else:
        reasons = "multiple risk indicators"

    intro = "primarily due to" if composite >= 26 else "due to minor indicators including"

    title_clause = ""
    if tender_title:
        short_title = tender_title[:60] + ("…" if len(tender_title) > 60 else "")
        title_clause = f' ("{short_title}")'

    return (
        f"This tender{title_clause} was flagged {cat_upper} Risk "
        f"(score {composite:.0f}/100) {intro} {reasons}; manual audit verification is recommended."
    )


def _extract_price_phrase(factor: FactorBreakdown) -> str:
    """Pull a concrete price phrase from the factor description."""
    d = factor.description
    # Description already has concrete numbers — surface key part
    if "outlier" in d.lower():
        return "a statistically anomalous bid amount"
    if "deviates" in d.lower():
        return "a bid amount that deviates from the category mean"
    if "mild" in d.lower():
        return "a mild price anomaly"
    return "a price anomaly"


def _extract_winner_phrase(
    factor: FactorBreakdown,
    department: Optional[str],
) -> str:
    """Pull the win-rate number from the stored description."""
    d    = factor.description
    dept = department or "this department"
    # Find "X of the last Y" pattern
    import re
    m = re.search(r"(\d+) of the last (\d+).*?(\d+\.?\d*)%", d)
    if m:
        wins, total, pct = m.group(1), m.group(2), m.group(3)
        return f"a {pct}% vendor win concentration in {dept} ({wins}/{total} tenders)"
    # Fallback: look for just the percentage
    m2 = re.search(r"(\d+\.?\d*)%", d)
    if m2:
        return f"a {m2.group(1)}% vendor win concentration in {dept}"
    return f"high vendor win concentration in {dept}"


def _extract_relation_phrase(factor: FactorBreakdown) -> str:
    """Summarise the relationship finding."""
    d = factor.description
    import re
    m = re.search(r"(\d+) of the (\d+) bidders", d)
    if m:
        n_conn, n_total = m.group(1), m.group(2)
        return f"{n_conn} of {n_total} bidders sharing corporate relationships"
    return "bidders with known corporate relationships to each other"


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------

def build_explanation(
    explanation_json: Optional[str],
    tender_title:     Optional[str] = None,
    department:       Optional[str] = None,
) -> ExplanationResult:
    """
    Parse the stored explanation_json and produce a full ExplanationResult.

    Parameters
    ----------
    explanation_json : JSON string from RiskAssessment.explanation_json
    tender_title     : optional, used in the summary sentence
    department       : optional, used in the repeated-winner sentence

    Returns
    -------
    ExplanationResult with factor_breakdown sorted by contribution (desc)
    and a plain-English summary_sentence.
    """
    # ── Parse stored JSON ─────────────────────────────────────────────────
    if not explanation_json:
        return _empty_explanation()

    try:
        data = json.loads(explanation_json)
    except (json.JSONDecodeError, ValueError):
        return _empty_explanation()

    composite     = float(data.get("composite_score") or 0.0)
    risk_category = str(data.get("risk_category", "insufficient_data" if composite is None else "low"))
    sub_scores    = data.get("sub_scores", {})
    weights       = data.get("weights", {})
    details       = data.get("detail", {})
    availability  = data.get("detector_availability", {})

    # ── Build per-factor breakdown ────────────────────────────────────────
    factor_names = [
        "price_anomaly", "repeated_winner", "vendor_relation",
        "bid_rotation", "cover_bidding", "complementary_bidding",
        "collusion_emergence",
    ]
    # Filter to factors that exist in sub_scores or default to present ones
    present_factors = [f for f in factor_names if f in sub_scores] or factor_names[:3]
    breakdowns: list[FactorBreakdown] = []

    for fname in present_factors:
        raw_val    = sub_scores.get(fname)
        is_avail   = availability.get(fname, {}).get("available", raw_val is not None)
        raw_sub    = float(raw_val) if raw_val is not None else 0.0
        raw_weight = float(weights.get(fname, 1.0 / len(present_factors)))
        contribution = round(raw_sub * raw_weight, 2) if (is_avail and raw_val is not None) else 0.0
        detail_d   = details.get(fname, {})

        if not is_avail or raw_val is None:
            reason = availability.get(fname, {}).get("reason") or "Required detector inputs are missing."
            desc = f"Unavailable ({reason})"
        elif fname == "price_anomaly":
            desc = _describe_price_anomaly(detail_d, raw_sub)
        elif fname == "repeated_winner":
            desc = _describe_repeated_winner(detail_d, raw_sub)
        elif fname == "vendor_relation":
            desc = _describe_vendor_relation(detail_d, raw_sub)
        elif fname == "bid_rotation":
            desc = _describe_bid_rotation(detail_d, raw_sub)
        elif fname == "cover_bidding":
            desc = _describe_cover_bidding(detail_d, raw_sub)
        elif fname == "complementary_bidding":
            desc = _describe_complementary_bidding(detail_d, raw_sub)
        elif fname == "collusion_emergence":
            desc = _describe_collusion_emergence(detail_d, raw_sub)
        else:
            desc = f"{fname.replace('_', ' ').capitalize()} indicator score {raw_sub:.1f}"

        breakdowns.append(FactorBreakdown(
            factor       = fname,
            label        = _FACTOR_LABELS.get(fname, fname.replace("_", " ").title()),
            sub_score    = round(raw_sub, 2),
            weight       = round(raw_weight, 3),
            contribution = contribution,
            description  = desc,
        ))

    # Sort by contribution descending
    breakdowns.sort(key=lambda f: f.contribution, reverse=True)
    if breakdowns:
        breakdowns[0].is_primary = True

    # ── Flagged factors ───────────────────────────────────────────────────
    flagged = [f.factor for f in breakdowns if f.sub_score >= 50]

    # ── Summary sentence ──────────────────────────────────────────────────
    summary = _build_summary_sentence(
        composite, risk_category, breakdowns, tender_title, department
    )

    return ExplanationResult(
        composite_score  = composite,
        risk_category    = risk_category,
        factor_breakdown = breakdowns,
        summary_sentence = summary,
        flagged_factors  = flagged,
    )


def _empty_explanation() -> ExplanationResult:
    return ExplanationResult(
        composite_score  = 0.0,
        risk_category    = "low",
        factor_breakdown = [],
        summary_sentence = "No risk assessment data available.",
        flagged_factors  = [],
    )
