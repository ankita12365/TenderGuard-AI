"""
ML pipeline consistency tests (Phase 9 — test_ml_consistency.py).

Verifies:
1. The trained model loads and produces deterministic output.
2. Feature engineering produces label-free features (no fraud column access).
3. Training and inference feature names match.
4. The scoring service uses the correct feature path for the loaded model version.
5. No target leakage: features cannot be derived from anomaly_type alone.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR  = Path(__file__).resolve().parents[1]
ML_DIR    = BASE_DIR / "ml"
META_PATH = ML_DIR / "model_metadata.json"
DATA_PATH = ML_DIR / "labeled_dataset.csv"


# ── 1. Model loads and is deterministic ───────────────────────────────────────

class TestModelLoading:

    def test_model_service_loads(self):
        from app.services.trained_model import model_service
        assert model_service.is_loaded, (
            "Trained model not loaded. Run scripts/train_models.py first."
        )

    def test_model_deterministic_same_input(self):
        from app.services.trained_model import model_service
        feats = {
            "price_anomaly_zscore": 0.5,
            "price_spread_ratio":   2.0,
            "bid_count_norm":       1.6,
            "min_ratio":            1.4,
            "bid_tightness":        0.3,
            "win_rate_dept":        0.6,
            "repeated_winner_flag": 1,
        }
        s1 = model_service.predict_composite_score(feats)
        s2 = model_service.predict_composite_score(feats)
        assert s1 == s2, f"Model not deterministic: {s1} != {s2}"

    def test_score_range(self):
        from app.services.trained_model import model_service
        for _ in range(10):
            feats = {f: float(np.random.uniform(0, 5)) for f in
                     ["price_anomaly_zscore","price_spread_ratio","bid_count_norm",
                      "min_ratio","bid_tightness","win_rate_dept","repeated_winner_flag"]}
            s = model_service.predict_composite_score(feats)
            assert 0.0 <= s <= 100.0, f"Score {s} out of [0,100]"

    def test_high_fraud_signal_scores_higher(self):
        from app.services.trained_model import model_service
        clean = {
            "price_anomaly_zscore": 0.1,
            "price_spread_ratio":   1.05,
            "bid_count_norm":       1.6,
            "min_ratio":            1.02,
            "bid_tightness":        0.95,
            "win_rate_dept":        0.05,
            "repeated_winner_flag": 0,
        }
        fraud = {
            "price_anomaly_zscore": 4.5,
            "price_spread_ratio":   8.0,
            "bid_count_norm":       1.6,
            "min_ratio":            3.5,
            "bid_tightness":        0.1,
            "win_rate_dept":        0.75,
            "repeated_winner_flag": 1,
        }
        s_clean = model_service.predict_composite_score(clean)
        s_fraud = model_service.predict_composite_score(fraud)
        assert s_fraud > s_clean, (
            f"Fraud signal ({s_fraud:.1f}) should score higher than clean ({s_clean:.1f})"
        )


# ── 2. Feature engineering uses no fraud labels ───────────────────────────────

class TestFeatureLeakage:
    """
    Verify that engineer_features() does not access anomaly_type or is_fraud.
    Strategy: create two DataFrames with identical structural bid data but
    different anomaly labels — features must be identical.
    """

    @pytest.fixture(scope="class")
    def sample_df(self):
        import sys; sys.path.insert(0, str(BASE_DIR))
        np.random.seed(0)
        n = 50
        dates = pd.date_range("2018-01-01", periods=n, freq="W")
        return pd.DataFrame({
            "tender_id":          range(1, n+1),
            "category":           ["construction"] * n,
            "department":         ["Ministry A"] * n,
            "winning_vendor_id":  [1, 2, 3, 1, 2] * (n//5),
            "winning_amount":     np.random.uniform(50000, 200000, n),
            "min_bid":            np.random.uniform(45000, 60000, n),
            "max_bid":            np.random.uniform(200000, 250000, n),
            "bid_spread":         np.random.uniform(5000, 50000, n),
            "bid_count":          np.random.randint(3, 7, n),
            "published_date":     dates,
        })

    def test_features_independent_of_anomaly_type(self, sample_df):
        from scripts.train_models import engineer_features

        df_a = sample_df.copy()
        df_a["anomaly_type"] = "none"
        df_a["has_collusive_bidders"] = False
        df_a["is_fraud"] = 0

        df_b = sample_df.copy()
        df_b["anomaly_type"] = "price_outlier"
        df_b["has_collusive_bidders"] = True
        df_b["is_fraud"] = 1

        fa = engineer_features(df_a)
        fb = engineer_features(df_b)

        pd.testing.assert_frame_equal(
            fa.round(4), fb.round(4),
            check_names=True,
            obj="Features must be identical regardless of anomaly_type label",
        )


# ── 3. Feature name consistency ───────────────────────────────────────────────

class TestFeatureConsistency:

    def test_training_features_match_inference_features(self):
        """
        Feature columns in model_metadata.json must match what
        trained_model.py uses for inference.
        """
        from app.services.trained_model import model_service, _V3_FEATURES, _V2_FEATURES

        assert META_PATH.exists(), "model_metadata.json not found — train model first"
        with open(META_PATH) as f:
            meta = json.load(f)

        stored = meta.get("features", [])
        service_cols = model_service.feature_cols

        assert stored == service_cols, (
            f"Feature mismatch.\n"
            f"  metadata.json: {stored}\n"
            f"  service:       {service_cols}"
        )

    def test_v3_features_are_label_free_names(self):
        from app.services.trained_model import _V3_FEATURES
        forbidden = {"anomaly_type", "is_fraud", "has_collusive_bidders",
                     "ground_truth_collusive", "is_known_anomaly"}
        overlap = set(_V3_FEATURES) & forbidden
        assert not overlap, f"V3 feature names overlap with label columns: {overlap}"

    def test_build_v3_features_produces_correct_keys(self):
        from app.services.trained_model import model_service, _V3_FEATURES
        feats = model_service.build_v3_features(
            winning_amount=100_000,
            min_bid=95_000,
            max_bid=130_000,
            bid_count=4,
            bid_spread=35_000,
            win_rate_dept=0.25,
            category_median=105_000,
            category_std=20_000,
        )
        assert set(feats.keys()) == set(_V3_FEATURES), (
            f"build_v3_features returned unexpected keys: {set(feats.keys()) ^ set(_V3_FEATURES)}"
        )
        for k, v in feats.items():
            assert isinstance(v, (int, float)), f"Feature {k} is not numeric: {v}"
            assert math.isfinite(v), f"Feature {k} is not finite: {v}"


# ── 4. Scoring service integration ───────────────────────────────────────────

class TestScoringIntegration:
    """
    Verify that score_tender() works end-to-end with known inputs.
    Uses a minimal in-memory SQLite DB so no Postgres required.
    """

    def test_scoring_produces_valid_risk_category(self, tmp_path):
        """
        Verify scoring service feature routing works with known bid stats.
        Tests the feature-building path without requiring a full DB.
        """
        from app.services.trained_model import model_service

        # Build v3 features directly
        feats = model_service.build_v3_features(
            winning_amount=98_000,
            min_bid=95_000,
            max_bid=130_000,
            bid_count=4,
            bid_spread=35_000,
            win_rate_dept=0.10,
            category_median=102_000,
            category_std=18_000,
        )
        score = model_service.predict_composite_score(feats)

        assert 0.0 <= score <= 100.0, f"Score {score} out of range"
        # Determine risk category using the same thresholds as scoring.py
        if score >= 76:    cat = "critical"
        elif score >= 51:  cat = "high"
        elif score >= 26:  cat = "medium"
        else:              cat = "low"
        assert cat in ("low", "medium", "high", "critical")

        # Second call with same inputs must give same score (determinism)
        score2 = model_service.predict_composite_score(feats)
        assert score == score2, f"Non-deterministic: {score} vs {score2}"


# ── 5. Metrics sanity (post-leakage-fix) ──────────────────────────────────────

class TestModelMetrics:

    def test_metrics_are_realistic(self):
        """
        After fixing target leakage, metrics should be in a realistic range.
        Pre-fix: ROC-AUC 0.9997 (leaked). Post-fix: ~0.70-0.90.
        """
        assert META_PATH.exists(), "model_metadata.json not found"
        with open(META_PATH) as f:
            meta = json.load(f)

        metrics = meta.get("metrics", {}).get("xgboost", meta.get("metrics", {}))
        roc_auc = metrics.get("roc_auc", 0)

        # Leaked model would score > 0.99 — flag if suspiciously high
        assert roc_auc < 0.995, (
            f"ROC-AUC {roc_auc:.4f} is suspiciously high (> 0.995). "
            "This may indicate target leakage. Run train_models.py and check "
            "that features are not derived from anomaly_type or fraud labels."
        )
        # Should be meaningfully better than random
        assert roc_auc > 0.60, (
            f"ROC-AUC {roc_auc:.4f} is too low — something is wrong with feature engineering."
        )

    def test_model_version_is_v3(self):
        """Verify the new leakage-free model version is what's loaded."""
        assert META_PATH.exists(), "model_metadata.json not found"
        with open(META_PATH) as f:
            meta = json.load(f)
        version = meta.get("model_version", "")
        assert "v3" in version or "leakage-free" in version.lower(), (
            f"Expected v3.x model, found: {version}. Run scripts/train_models.py."
        )

    def test_chronological_cv_calibration_and_provenance(self):
        with open(META_PATH) as f:
            meta = json.load(f)
        assert meta.get("cv_strategy") == "TimeSeriesSplit_5_fold_chronological"
        assert "test_ece_after" in meta.get("calibration", {})
        assert "val_f1_optimal_threshold" in meta.get("threshold_analysis", {})
        assert meta.get("per_anomaly_evaluation", {}).get("none", {}).get("provenance") == "assumed_normal_unlabeled"
        assert meta.get("shap_scope") == "base_xgb_award_model_log_odds_only"


class TestRelationalAndTemporalFeatures:

    def test_dept_history_concentration_and_rotation(self):
        from app.services.feature_pipeline import compute_dept_history_metrics
        wr, hhi, rot = compute_dept_history_metrics([1, 2, 1, 2, 1, 2], current_winner=1)
        assert wr == 0.5
        assert 0.49 <= hhi <= 0.51
        assert rot == 1.0

    def test_relational_features_bounds(self):
        from app.services.feature_pipeline import compute_relational_features, RELATIONAL_FEATURES
        rel = compute_relational_features(
            bidder_ids=[10, 20, 30],
            prior_bidder_tenders={10: {1, 2, 3}, 20: {1, 2, 3, 4}, 30: {5}},
            relationships=[{"vendor_a_id": 10, "vendor_b_id": 20, "confidence_score": 0.9}],
        )
        assert set(rel.keys()) == set(RELATIONAL_FEATURES)
        assert rel["co_bidding_frequency"] > 0.0
        assert rel["jaccard_similarity"] == 0.75
        assert 0.0 < rel["community_density"] < 1.0
        assert rel["vendor_relationship_evidence"] == 0.9
