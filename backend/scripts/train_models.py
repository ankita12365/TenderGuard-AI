#!/usr/bin/env python
"""
TenderGuard AI — ML Model Training Pipeline (v3.1 Calibrated & Leakage-Free)

Guarantees:
  1. Zero target leakage: uses `app.services.feature_pipeline.compute_time_aware_dataset_features`,
     the exact same pure-Python feature computation used at inference time.
  2. Strictly time-aware: category price medians/stds and department win rates are
     computed solely from earlier tenders (published_date < t.published_date).
  3. Chronological + date-grouped split (70% train / 15% val / 15% test).
  4. Independent validation-set probability calibration (Platt sigmoid vs Isotonic,
     selected by validation Brier score).
  5. Model comparison across Logistic Regression, Random Forest, and XGBoost.
  6. Genuine TreeSHAP explanations via XGBoost `pred_contribs=True` (exact TreeSHAP).
  7. Ablation study and real-vs-synthetic provenance reporting.

Usage:
  python scripts/train_models.py [--no-save]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.services.feature_pipeline import (  # noqa: E402
    MODEL_FEATURES,
    compute_time_aware_dataset_features,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("train_models")

SEED = 42
MODEL_VERSION = "v3.1-calibrated-leakage-free"
ML_DIR = BASE_DIR / "ml"
DATA_PATH = ML_DIR / "labeled_dataset.csv"
MODEL_PATH = ML_DIR / "composite_xgb.joblib"
META_PATH = ML_DIR / "model_metadata.json"
SPLIT_PATH = ML_DIR / "split_indices.json"

FEATURE_COLS = MODEL_FEATURES

_STALE_LEAKED_COLS = [
    "is_fraud",
    "price_anomaly",
    "repeated_winner",
    "vendor_relation",
    "bid_rotation",
    "cover_bidding",
    "complementary_bidding",
    "collusion_emergence",
]


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Delegate directly to the shared time-aware feature pipeline."""
    return compute_time_aware_dataset_features(df)


def evaluate_model(name: str, model, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    """Compute classification, ranking, and calibration metrics on test set."""
    prob = np.clip(model.predict_proba(X_test)[:, 1], 1e-6, 1 - 1e-6)
    pred = (prob >= 0.50).astype(int)

    tn, fp, fn, tp = confusion_matrix(y_test, pred, labels=[0, 1]).ravel()

    metrics = {
        "accuracy":    round(float((tp + tn) / max(1, tp + tn + fp + fn)), 4),
        "precision":   round(float(precision_score(y_test, pred, zero_division=0)), 4),
        "recall":      round(float(recall_score(y_test, pred, zero_division=0)), 4),
        "f1_score":    round(float(f1_score(y_test, pred, zero_division=0)), 4),
        "roc_auc":     round(float(roc_auc_score(y_test, prob)), 4),
        "pr_auc":      round(float(average_precision_score(y_test, prob)), 4),
        "brier_score": round(float(brier_score_loss(y_test, prob)), 4),
        "log_loss":    round(float(log_loss(y_test, prob)), 4),
    }
    logger.info(
        "[%s] acc=%.4f prec=%.4f rec=%.4f f1=%.4f auc=%.4f pr_auc=%.4f brier=%.4f",
        name,
        metrics["accuracy"],
        metrics["precision"],
        metrics["recall"],
        metrics["f1_score"],
        metrics["roc_auc"],
        metrics["pr_auc"],
        metrics["brier_score"],
    )
    logger.info("[%s] confusion TN=%d FP=%d FN=%d TP=%d", name, tn, fp, fn, tp)
    return {
        **metrics,
        "confusion_matrix": {"TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp)},
    }


def ablation_study(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    scale_pos: float,
) -> dict:
    """Leave-one-out ablation: train without each feature and report AUC and PR-AUC."""
    logger.info("Running ablation study (leave-one-out)...")
    results = {}
    for col in FEATURE_COLS:
        remaining = [c for c in FEATURE_COLS if c != col]
        m = xgb.XGBClassifier(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.80,
            colsample_bytree=0.80,
            scale_pos_weight=scale_pos,
            random_state=SEED,
            eval_metric="aucpr",
            tree_method="hist",
            n_jobs=2,
        )
        m.fit(X_train[remaining], y_train, verbose=False)
        prob = m.predict_proba(X_test[remaining])[:, 1]
        auc = round(float(roc_auc_score(y_test, prob)), 4)
        pr_auc = round(float(average_precision_score(y_test, prob)), 4)
        results[col] = {"roc_auc": auc, "pr_auc": pr_auc}
        logger.info("  Without %-22s ROC-AUC=%.4f PR-AUC=%.4f", col, auc, pr_auc)
    return results


def _compute_treeshap_summary(xgb_clf: xgb.XGBClassifier, X_sample: pd.DataFrame) -> dict[str, float]:
    """Compute exact TreeSHAP mean(|phi|) via XGBoost native pred_contribs."""
    dmat = xgb.DMatrix(X_sample[FEATURE_COLS], feature_names=FEATURE_COLS)
    contribs = xgb_clf.get_booster().predict(dmat, pred_contribs=True)
    # Last column is bias/expected value; first len(FEATURE_COLS) are feature SHAP values
    phi = contribs[:, : len(FEATURE_COLS)]
    mean_abs = np.abs(phi).mean(axis=0)
    summary = {col: round(float(mean_abs[i]), 5) for i, col in enumerate(FEATURE_COLS)}
    return dict(sorted(summary.items(), key=lambda item: -item[1]))


def _chronological_grouped_split(df: pd.DataFrame, y: pd.Series):
    """
    Split chronologically by published_date while keeping tenders sharing the exact
    boundary date together so no same-day leakage occurs across train/val/test.
    """
    dates = pd.to_datetime(df["published_date"], errors="coerce")
    if dates.notna().mean() <= 0.5:
        idx_tr, idx_tmp = train_test_split(df.index, test_size=0.30, random_state=SEED, stratify=y)
        idx_vl, idx_ts = train_test_split(idx_tmp, test_size=0.50, random_state=SEED, stratify=y.loc[idx_tmp])
        return (
            df.index.isin(idx_tr),
            df.index.isin(idx_vl),
            df.index.isin(idx_ts),
            "stratified_fallback",
        )

    order = dates.rank(method="min", na_option="bottom").values
    n = len(df)
    sorted_vals = np.sort(order)
    t_cut = sorted_vals[int(n * 0.70)]
    v_cut = sorted_vals[int(n * 0.85)]

    train_mask = order <= t_cut
    val_mask = (order > t_cut) & (order <= v_cut)
    test_mask = order > v_cut
    return train_mask, val_mask, test_mask, "chronological_date_grouped"


def train(save: bool = True) -> dict:
    logger.info("TenderGuard AI — ML Training Pipeline (%s)", MODEL_VERSION)

    if not DATA_PATH.exists():
        logger.error("Dataset not found at %s.", DATA_PATH)
        sys.exit(1)

    df = pd.read_csv(DATA_PATH)
    logger.info("Loaded %d rows from %s", len(df), DATA_PATH)

    if "anomaly_type" not in df.columns:
        logger.error("anomaly_type column missing.")
        sys.exit(1)

    # Strip legacy leaked columns from CSV on save so no stale synthetic features remain
    stale_present = [c for c in _STALE_LEAKED_COLS if c in df.columns]
    if stale_present and save:
        clean_df = df.drop(columns=stale_present)
        clean_df.to_csv(DATA_PATH, index=False)
        logger.info("Removed legacy leaked columns from %s: %s", DATA_PATH.name, stale_present)

    y = (df["anomaly_type"].fillna("none") != "none").astype(int)
    anomaly_counts = df["anomaly_type"].fillna("none").value_counts().to_dict()
    source_counts = df["source"].fillna("unknown").value_counts().to_dict() if "source" in df.columns else {}

    # Time-aware, label-free feature engineering
    logger.info("Computing strictly time-aware, label-free features...")
    X = engineer_features(df)

    # Chronological + date-grouped split
    train_mask, val_mask, test_mask, split_strategy = _chronological_grouped_split(df, y)
    X_train, y_train = X[train_mask], y[train_mask]
    X_val, y_val = X[val_mask], y[val_mask]
    X_test, y_test = X[test_mask], y[test_mask]

    logger.info(
        "Split (%s): train=%d (fraud=%.2f%%) val=%d (%.2f%%) test=%d (%.2f%%)",
        split_strategy,
        len(X_train), y_train.mean() * 100,
        len(X_val), y_val.mean() * 100,
        len(X_test), y_test.mean() * 100,
    )

    if save:
        split_indices = {
            "train": df[train_mask].index.tolist(),
            "val": df[val_mask].index.tolist(),
            "test": df[test_mask].index.tolist(),
            "seed": SEED,
            "split_type": split_strategy,
            "train_count": int(len(X_train)),
            "val_count": int(len(X_val)),
            "test_count": int(len(X_test)),
        }
        with open(SPLIT_PATH, "w", encoding="utf-8") as f:
            json.dump(split_indices, f, indent=2)

    # 1. Logistic Regression
    lr_pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=SEED, C=0.5)),
    ])
    lr_pipe.fit(X_train, y_train)
    lr_metrics = evaluate_model("LogisticRegression", lr_pipe, X_test, y_test)

    # 2. Random Forest
    rf = RandomForestClassifier(
        n_estimators=200, max_depth=6, class_weight="balanced",
        random_state=SEED, n_jobs=-1,
    )
    rf.fit(X_train, y_train)
    rf_metrics = evaluate_model("RandomForest", rf, X_test, y_test)

    # 3. XGBoost (base uncalibrated + validation-calibrated)
    scale_pos = int((y_train == 0).sum()) / max(1, int((y_train == 1).sum()))
    xgb_clf = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.80,
        colsample_bytree=0.80,
        scale_pos_weight=scale_pos,
        random_state=SEED,
        eval_metric="aucpr",
        early_stopping_rounds=20,
        tree_method="hist",
        n_jobs=2,
    )
    xgb_clf.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=False)
    xgb_uncal_metrics = evaluate_model("XGBoost-Uncalibrated", xgb_clf, X_test, y_test)

    # Calibrate on independent validation split (compare sigmoid vs isotonic by val Brier score)
    cal_candidates = {}
    for method in ("sigmoid", "isotonic"):
        cal = CalibratedClassifierCV(xgb_clf, method=method, cv="prefit")
        cal.fit(X_val, y_val)
        val_prob = np.clip(cal.predict_proba(X_val)[:, 1], 1e-6, 1 - 1e-6)
        cal_candidates[method] = (cal, float(brier_score_loss(y_val, val_prob)))

    best_cal_method = min(cal_candidates, key=lambda m: cal_candidates[m][1])
    cal_clf, val_brier = cal_candidates[best_cal_method]
    logger.info("Selected calibration method '%s' (val Brier=%.4f)", best_cal_method, val_brier)
    xgb_cal_metrics = evaluate_model(f"XGBoost-Calibrated({best_cal_method})", cal_clf, X_test, y_test)

    # Per-anomaly recall breakdown on test set (separating synthetic anomaly types)
    test_anomalies = df.loc[test_mask, "anomaly_type"].fillna("none")
    test_prob = cal_clf.predict_proba(X_test)[:, 1]
    test_pred = (test_prob >= 0.50).astype(int)
    per_anomaly_eval = {}
    for atype in sorted(test_anomalies.unique()):
        sub_mask = (test_anomalies == atype).values
        count = int(sub_mask.sum())
        if atype == "none":
            fp_rate = round(float(test_pred[sub_mask].mean()), 4) if count else 0.0
            per_anomaly_eval[atype] = {
                "count": count,
                "provenance": "real_clean_records",
                "false_positive_rate": fp_rate,
            }
        else:
            rec = round(float(test_pred[sub_mask].mean()), 4) if count else 0.0
            per_anomaly_eval[atype] = {
                "count": count,
                "provenance": "synthetic_anomaly_injection",
                "recall": rec,
                "mean_predicted_prob": round(float(test_prob[sub_mask].mean()), 4) if count else 0.0,
            }

    # 5-fold CV on train+val
    X_cv = pd.concat([X_train, X_val])
    y_cv = pd.concat([y_train, y_val])
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    cv_aucs, cv_f1s = [], []
    for fold, (tr_i, vl_i) in enumerate(cv.split(X_cv, y_cv), 1):
        m = xgb.XGBClassifier(
            n_estimators=200, max_depth=4, learning_rate=0.05,
            subsample=0.80, colsample_bytree=0.80,
            scale_pos_weight=scale_pos,
            random_state=SEED + fold, eval_metric="aucpr",
            tree_method="hist", n_jobs=2,
        )
        m.fit(X_cv.iloc[tr_i], y_cv.iloc[tr_i], verbose=False)
        prob = m.predict_proba(X_cv.iloc[vl_i])[:, 1]
        pred = (prob >= 0.50).astype(int)
        cv_aucs.append(roc_auc_score(y_cv.iloc[vl_i], prob))
        cv_f1s.append(f1_score(y_cv.iloc[vl_i], pred, zero_division=0))

    cv_auc_mean = float(np.mean(cv_aucs))
    cv_auc_std = float(np.std(cv_aucs))
    cv_f1_mean = float(np.mean(cv_f1s))
    cv_f1_std = float(np.std(cv_f1s))

    # Ablation study
    ablation_results = ablation_study(X_train, y_train, X_test, y_test, scale_pos)

    # Genuine TreeSHAP feature attribution
    shap_summary = _compute_treeshap_summary(xgb_clf, X_test.iloc[:500])
    logger.info("TreeSHAP mean(|phi|): %s", shap_summary)

    xgb_importance = {
        col: round(float(imp), 6)
        for col, imp in zip(FEATURE_COLS, xgb_clf.feature_importances_)
    }
    xgb_importance = dict(sorted(xgb_importance.items(), key=lambda x: -x[1]))

    if save:
        bundle = {
            "calibrated_model": cal_clf,
            "base_xgb": xgb_clf,
            "features": FEATURE_COLS,
            "model_version": MODEL_VERSION,
            "calibration_method": best_cal_method,
        }
        joblib.dump(bundle, MODEL_PATH)
        logger.info("Saved calibrated model bundle -> %s", MODEL_PATH)

    metadata = {
        "model_name": "TenderGuard Composite XGBoost Classifier",
        "model_version": MODEL_VERSION,
        "trained_at": pd.Timestamp.now().isoformat(),
        "random_seed": SEED,
        "leakage_fix": (
            "Features computed via app.services.feature_pipeline.compute_time_aware_dataset_features "
            "using strictly prior tenders (published_date < t.published_date). Zero label access."
        ),
        "feature_engineering": "time-aware label-free structural & historical bid statistics",
        "split_strategy": split_strategy,
        "total_records": int(len(df)),
        "dataset_provenance": {
            "source_counts": {str(k): int(v) for k, v in source_counts.items()},
            "anomaly_counts": {str(k): int(v) for k, v in anomaly_counts.items()},
            "real_clean_records": int(anomaly_counts.get("none", 0)),
            "synthetic_anomaly_records": int(len(df) - anomaly_counts.get("none", 0)),
        },
        "split": {
            "train": int(len(X_train)),
            "val": int(len(X_val)),
            "test": int(len(X_test)),
        },
        "class_distribution": {
            "train_fraud_rate": round(float(y_train.mean()), 4),
            "val_fraud_rate": round(float(y_val.mean()), 4),
            "test_fraud_rate": round(float(y_test.mean()), 4),
        },
        "features": FEATURE_COLS,
        "feature_importance_xgb": xgb_importance,
        "shap_mean_abs": shap_summary,
        "ablation_study": ablation_results,
        "ablation_auc_without_feature": {k: v["roc_auc"] for k, v in ablation_results.items()},
        "calibration": {
            "method": best_cal_method,
            "validation_brier_score": round(val_brier, 4),
            "test_brier_before_calibration": xgb_uncal_metrics["brier_score"],
            "test_brier_after_calibration": xgb_cal_metrics["brier_score"],
            "test_log_loss_before": xgb_uncal_metrics["log_loss"],
            "test_log_loss_after": xgb_cal_metrics["log_loss"],
        },
        "metrics": {
            "xgboost": {
                **xgb_cal_metrics,
                "cv_auc_mean": round(cv_auc_mean, 4),
                "cv_auc_std": round(cv_auc_std, 4),
                "cv_f1_mean": round(cv_f1_mean, 4),
                "cv_f1_std": round(cv_f1_std, 4),
            },
            "xgboost_uncalibrated": xgb_uncal_metrics,
            "logistic_regression": lr_metrics,
            "random_forest": rf_metrics,
        },
        "per_anomaly_evaluation": per_anomaly_eval,
        "best_model": "xgboost",
        "hyperparameters": {
            "n_estimators": 300,
            "max_depth": 4,
            "learning_rate": 0.05,
            "subsample": 0.80,
            "colsample_bytree": 0.80,
            "scale_pos_weight": round(scale_pos, 3),
            "early_stopping_rounds": 20,
        },
        "risk_cutoffs": {
            "critical": 76,
            "high": 51,
            "medium": 26,
            "low": 0,
        },
        "inference_note": (
            "Training and live inference share app.services.feature_pipeline. "
            "Probabilities are calibrated on the validation split, and local explanations "
            "use exact TreeSHAP contributions from the underlying XGBoost booster."
        ),
    }

    if save:
        with open(META_PATH, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)
        logger.info("Saved metadata -> %s", META_PATH)

    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-save", action="store_true", help="Run training without saving artifacts")
    args = parser.parse_args()
    train(save=not args.no_save)
