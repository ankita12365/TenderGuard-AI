"""
Trained ML Model Service — TenderGuard AI.

Loads the calibrated, leakage-free XGBoost bundle produced by
`scripts/train_models.py` and routes inference through the shared
`app.services.feature_pipeline` module so training and live scoring use
identical feature names, order, scales, and definitions.

Also provides exact local TreeSHAP explanations via XGBoost `pred_contribs=True`.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

import numpy as np

from app.services.feature_pipeline import MODEL_FEATURES, build_feature_vector

logger = logging.getLogger(__name__)

_V3_FEATURES = MODEL_FEATURES
_V2_FEATURES = _V3_FEATURES  # Unified single feature schema — no zero-defaulted legacy features


class TrainedModelService:
    def __init__(self) -> None:
        self.model: Any = None
        self.base_xgb: Any = None
        self.metadata: dict[str, Any] = {}
        self.is_loaded: bool = False
        self._model_version: str = "unknown"
        self._feature_cols: list[str] = list(MODEL_FEATURES)
        self._load_model()

    def _load_model(self) -> None:
        base_dir = Path(__file__).resolve().parents[2]
        model_path = base_dir / "ml" / "composite_xgb.joblib"
        meta_path = base_dir / "ml" / "model_metadata.json"

        if meta_path.exists():
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
                self._model_version = self.metadata.get("model_version", "unknown")
                stored_features = self.metadata.get("features", [])
                if stored_features:
                    self._feature_cols = list(stored_features)
            except Exception as e:
                logger.warning("Failed to load model metadata: %s", e)

        if model_path.exists():
            try:
                import joblib
                loaded = joblib.load(model_path)
                if isinstance(loaded, dict) and "calibrated_model" in loaded:
                    self.model = loaded["calibrated_model"]
                    self.base_xgb = loaded.get("base_xgb")
                    self._feature_cols = list(loaded.get("features", self._feature_cols))
                    self._model_version = loaded.get("model_version", self._model_version)
                else:
                    self.model = loaded
                    self.base_xgb = loaded
                self.is_loaded = True
                logger.info(
                    "Loaded model %s from %s (features: %s)",
                    self._model_version, model_path, self._feature_cols,
                )
            except Exception as e:
                logger.warning("Failed to load model: %s. Using heuristic fallback.", e)
                self.is_loaded = False
        else:
            logger.info("No trained model at %s. Running heuristic fallback.", model_path)
            self.is_loaded = False

    def reload(self) -> None:
        """Reload model artifacts from disk (e.g. after retraining)."""
        self._load_model()

    @property
    def feature_cols(self) -> list[str]:
        return list(self._feature_cols)

    @property
    def is_v3(self) -> bool:
        return self._feature_cols == MODEL_FEATURES

    def predict_composite_score(self, feature_dict: dict[str, float]) -> float:
        """
        Score a tender given the canonical feature dict.
        Returns a calibrated composite probability scaled to 0–100.
        """
        if not self.is_loaded or self.model is None:
            return self._heuristic_fallback(feature_dict)

        try:
            x = np.array(
                [[float(feature_dict[c]) for c in self._feature_cols]],
                dtype=np.float32,
            )
            if hasattr(self.model, "predict_proba"):
                prob = float(self.model.predict_proba(x)[0, 1]) * 100.0
                return round(min(max(prob, 0.0), 100.0), 2)
            pred = float(self.model.predict(x)[0])
            return round(min(max(pred, 0.0), 100.0), 2)
        except KeyError as missing:
            logger.warning("Missing feature %s in inference dict; falling back to heuristic.", missing)
            return self._heuristic_fallback(feature_dict)
        except Exception as e:
            logger.warning("Model inference error: %s. Falling back to heuristic.", e)
            return self._heuristic_fallback(feature_dict)

    def explain_local(self, feature_dict: dict[str, float]) -> dict[str, Any]:
        """
        Compute exact local TreeSHAP contributions for a single feature vector
        using XGBoost's native `pred_contribs=True` (TreeSHAP in log-odds space).
        """
        if not self.is_loaded or self.base_xgb is None:
            return {"available": False, "method": "unavailable", "contributions": {}, "base_value": 0.0}

        try:
            import xgboost as xgb
            if not hasattr(self.base_xgb, "get_booster"):
                return {"available": False, "method": "non_tree_model", "contributions": {}, "base_value": 0.0}

            row = [[float(feature_dict[c]) for c in self._feature_cols]]
            dmat = xgb.DMatrix(np.array(row, dtype=np.float32), feature_names=self._feature_cols)
            contribs = self.base_xgb.get_booster().predict(dmat, pred_contribs=True)[0]
            phi = {
                col: round(float(contribs[i]), 5)
                for i, col in enumerate(self._feature_cols)
            }
            base_val = round(float(contribs[len(self._feature_cols)]), 5)
            return {
                "available": True,
                "method": "treeshap_xgb_log_odds",
                "scope": "ml_base_model_only",
                "note": (
                    "Exact TreeSHAP log-odds contributions for the base XGBoost ML classifier "
                    "(before isotonic probability calibration and before any hybrid relational blend)."
                ),
                "base_value": base_val,
                "contributions": dict(sorted(phi.items(), key=lambda kv: -abs(kv[1]))),
            }
        except Exception as exc:
            logger.warning("Local TreeSHAP computation failed: %s", exc)
            return {"available": False, "method": "error", "contributions": {}, "base_value": 0.0}

    def build_v3_features(
        self,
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
        """Build the canonical feature dict using the shared training/inference pipeline."""
        return build_feature_vector(
            winning_amount=winning_amount,
            min_bid=min_bid,
            max_bid=max_bid,
            bid_count=bid_count,
            bid_spread=bid_spread,
            win_rate_dept=win_rate_dept,
            category_median=category_median,
            category_std=category_std,
            historical_concentration=historical_concentration,
            bid_rotation_frequency=bid_rotation_frequency,
        )

    def _heuristic_fallback(self, feature_dict: dict[str, float]) -> float:
        """Equal-weight average fallback when no trained model is loaded."""
        vals = [float(v) for v in feature_dict.values() if isinstance(v, (int, float))]
        if not vals:
            return 0.0
        return round(min(max(sum(vals) / len(vals), 0.0), 100.0), 2)

    def get_metadata(self) -> dict[str, Any]:
        """Return model metadata for Model Studio and diagnostics."""
        if not self.metadata:
            return {
                "model_name": "TenderGuard Composite Classifier",
                "model_version": "not-trained",
                "status": "run scripts/train_models.py to train",
                "features": MODEL_FEATURES,
                "metrics": {},
            }
        return self.metadata


model_service = TrainedModelService()
