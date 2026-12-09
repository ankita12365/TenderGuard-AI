"""
Bill of Quantities (BOQ) Price Intelligence Service — TenderGuard AI.

Implements 6 complementary item-level pricing algorithms on `boq_items`:
  1. Z-score outlier detection per item
  2. Median Absolute Deviation (MAD) robust outlier detection
  3. Percentage deviation vs benchmark price (or cross-bidder median)
  4. Cosine similarity across vendor unit-price vectors
  5. Pearson correlation across vendor unit-price vectors
  6. Isolation Forest multidimensional item-price anomaly detection
  7. TF-IDF item description matching when item codes vary across bids
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.models.boq_item import BoqItem
from app.models.vendor import Vendor


def _safe_pearson(a: list[float], b: list[float]) -> float:
    if len(a) < 2:
        return 0.0
    xa = np.array(a, dtype=float)
    xb = np.array(b, dtype=float)
    if np.std(xa) < 1e-9 or np.std(xb) < 1e-9:
        return 0.0
    r = float(np.corrcoef(xa, xb)[0, 1])
    return 0.0 if math.isnan(r) else r


def _safe_cosine(a: list[float], b: list[float]) -> float:
    if not a:
        return 0.0
    xa = np.array(a, dtype=float)
    xb = np.array(b, dtype=float)
    na = float(np.linalg.norm(xa))
    nb = float(np.linalg.norm(xb))
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    return float(np.dot(xa, xb) / (na * nb))


def analyze_tender_boq(tender_id: int, db: Session) -> dict[str, Any]:
    """Analyze item-level BOQ bids for a tender."""
    rows = db.query(BoqItem).filter(BoqItem.tender_id == tender_id).all()
    if not rows:
        return {
            "tender_id": tender_id,
            "available": False,
            "item_count": 0,
            "vendor_count": 0,
            "items": [],
            "outliers": [],
            "vendor_correlations": [],
            "tfidf_description_matches": [],
            "isolation_forest_anomalies": [],
            "boq_risk_score": None,
            "findings": [],
        }

    vendor_ids = sorted({r.vendor_id for r in rows})
    v_map = {
        v.id: v.name
        for v in db.query(Vendor.id, Vendor.name).filter(Vendor.id.in_(vendor_ids)).all()
    }

    # Group by item_code cleanly
    by_code: dict[str, list[BoqItem]] = defaultdict(list)
    for r in rows:
        by_code[r.item_code].append(r)

    items_out: list[dict[str, Any]] = []
    outliers: list[dict[str, Any]] = []
    vendor_price_vecs: dict[int, dict[str, float]] = defaultdict(dict)
    iso_samples: list[dict[str, Any]] = []

    for code, grp in sorted(by_code.items()):
        prices = [float(g.unit_price) for g in grp if g.unit_price is not None]
        if not prices:
            continue
        arr = np.array(prices, dtype=float)
        explicit_bm = next((float(g.benchmark_price) for g in grp if g.benchmark_price and g.benchmark_price > 0), None)
        median_p = float(np.median(arr))
        benchmark = explicit_bm if explicit_bm is not None else median_p
        mean_p = float(np.mean(arr))
        std_p = float(np.std(arr)) if len(arr) > 1 else 0.0
        mad = float(np.median(np.abs(arr - median_p)))
        # Consistency constant for normal MAD
        mad_scale = 1.4826 * mad if mad > 1e-9 else 0.0

        vendor_entries = {}
        for g in grp:
            up = float(g.unit_price)
            pct_dev = ((up - benchmark) / benchmark * 100.0) if benchmark > 0 else 0.0
            z = ((up - mean_p) / std_p) if std_p > 1e-9 else 0.0
            mad_z = ((up - median_p) / mad_scale) if mad_scale > 1e-9 else 0.0
            is_outlier = (abs(pct_dev) >= 35.0) or (abs(z) >= 2.0) or (abs(mad_z) >= 2.5)
            vname = v_map.get(g.vendor_id, f"Vendor #{g.vendor_id}")

            vendor_entries[str(g.vendor_id)] = {
                "vendor_id": g.vendor_id,
                "vendor_name": vname,
                "unit_price": round(up, 2),
                "total_amount": round(float(g.total_amount if g.total_amount is not None else up * g.quantity), 2),
                "pct_deviation": round(pct_dev, 2),
                "z_score": round(z, 3),
                "mad_z": round(mad_z, 3),
                "is_outlier": bool(is_outlier),
            }
            vendor_price_vecs[g.vendor_id][code] = up / max(benchmark, 1e-6)
            iso_samples.append({
                "item_code": code,
                "item_description": g.item_description,
                "vendor_id": g.vendor_id,
                "vendor_name": vname,
                "unit_price": up,
                "benchmark_price": benchmark,
                "ratio": up / max(benchmark, 1e-6),
                "abs_pct_dev": abs(pct_dev),
            })

            if is_outlier:
                outliers.append({
                    "item_code": code,
                    "item_description": g.item_description,
                    "unit": g.unit or "",
                    "vendor_id": g.vendor_id,
                    "vendor_name": vname,
                    "unit_price": round(up, 2),
                    "benchmark_price": round(benchmark, 2),
                    "pct_deviation": round(pct_dev, 2),
                    "z_score": round(z, 3),
                    "mad_z": round(mad_z, 3),
                    "currency": g.currency,
                })

        items_out.append({
            "item_code": code,
            "item_description": grp[0].item_description,
            "quantity": grp[0].quantity,
            "unit": grp[0].unit or "",
            "currency": grp[0].currency,
            "benchmark_price": round(benchmark, 2),
            "median_price": round(median_p, 2),
            "vendors": list(vendor_entries.values()),
        })

    # Pairwise Cosine Similarity & Pearson Correlation across aligned vendor item vectors
    vendor_correlations: list[dict[str, Any]] = []
    aligned_codes = sorted(by_code.keys())
    if len(vendor_ids) >= 2 and len(aligned_codes) >= 2:
        for i in range(len(vendor_ids)):
            for j in range(i + 1, len(vendor_ids)):
                va, vb = vendor_ids[i], vendor_ids[j]
                shared_codes = [c for c in aligned_codes if c in vendor_price_vecs[va] and c in vendor_price_vecs[vb]]
                if len(shared_codes) < 2:
                    continue
                vec_a = [vendor_price_vecs[va][c] for c in shared_codes]
                vec_b = [vendor_price_vecs[vb][c] for c in shared_codes]
                cos_s = _safe_cosine(vec_a, vec_b)
                pear_r = _safe_pearson(vec_a, vec_b)
                vendor_correlations.append({
                    "vendor_a_id": va,
                    "vendor_a_name": v_map.get(va, f"Vendor #{va}"),
                    "vendor_b_id": vb,
                    "vendor_b_name": v_map.get(vb, f"Vendor #{vb}"),
                    "shared_items": len(shared_codes),
                    "cosine_similarity": round(cos_s, 4),
                    "pearson_correlation": round(pear_r, 4),
                    "suspicious_parallel_pricing": bool(cos_s >= 0.992 or pear_r >= 0.98),
                })

    # Isolation Forest multidimensional anomaly detection across item (ratio, abs_pct_dev)
    iso_anomalies: list[dict[str, Any]] = []
    if len(iso_samples) >= 6:
        X_iso = np.array([[s["ratio"], s["abs_pct_dev"]] for s in iso_samples], dtype=float)
        clf = IsolationForest(contamination=0.15, random_state=42, n_estimators=100)
        preds = clf.fit_predict(X_iso)
        scores = clf.decision_function(X_iso)
        for idx, pred in enumerate(preds):
            if pred == -1 and iso_samples[idx]["abs_pct_dev"] >= 20.0:
                iso_anomalies.append({
                    **iso_samples[idx],
                    "decision_score": round(float(scores[idx]), 4),
                })

    # TF-IDF item description matching across distinct item_codes
    tfidf_matches: list[dict[str, Any]] = []
    if len(items_out) >= 2:
        descs = [it["item_description"] for it in items_out]
        try:
            vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
            mat = vec.fit_transform(descs)
            sim_mat = cosine_similarity(mat)
            for i in range(len(items_out)):
                for j in range(i + 1, len(items_out)):
                    s_val = float(sim_mat[i, j])
                    if s_val >= 0.45:
                        tfidf_matches.append({
                            "item_code_a": items_out[i]["item_code"],
                            "description_a": items_out[i]["item_description"],
                            "item_code_b": items_out[j]["item_code"],
                            "description_b": items_out[j]["item_description"],
                            "tfidf_similarity": round(s_val, 4),
                        })
        except ValueError:
            pass

    outliers.sort(key=lambda o: -abs(o["pct_deviation"]))
    findings = [
        (
            f"{o['vendor_name']}'s {o['item_description']} ({o['item_code']}) price is "
            f"{abs(o['pct_deviation']):.2f}% {'above' if o['pct_deviation'] >= 0 else 'below'} the benchmark "
            f"({o['currency']} {o['unit_price']:,.2f} vs {o['benchmark_price']:,.2f})."
        )
        for o in outliers[:5]
    ]

    max_dev = max((abs(o["pct_deviation"]) for o in outliers), default=0.0)
    boq_score = min(100.0, round(max_dev * 0.8 + len(outliers) * 10.0, 2)) if (outliers or iso_anomalies) else 5.0

    return {
        "tender_id": tender_id,
        "available": True,
        "item_count": len(items_out),
        "record_count": len(rows),
        "vendor_count": len(vendor_ids),
        "vendors": [{"vendor_id": vid, "vendor_name": v_map.get(vid, f"Vendor #{vid}")} for vid in vendor_ids],
        "items": items_out,
        "outliers": outliers,
        "vendor_correlations": vendor_correlations,
        "tfidf_description_matches": tfidf_matches,
        "isolation_forest_anomalies": iso_anomalies,
        "boq_risk_score": boq_score,
        "findings": findings,
    }
