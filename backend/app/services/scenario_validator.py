"""
Automated Demo Scenario Validation Runner — TenderGuard AI.

Imports each workbook in `sample_data/demo/` into a fresh isolated database
using the real multi-sheet ingestion endpoint, runs the real scoring pipeline
in chronological order, and compares actual detector signals and risk categories
against `sample_data/demo/expected_results.json`.

Never hardcodes or special-cases demonstration records.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.risk_policy import FLAG_THRESHOLD
from app.core.security import create_access_token
from app.main import app as fastapi_app
from app.models import QuarantineRecord, RiskAssessment, Tender
from app.services.scoring import score_tender

logger = logging.getLogger(__name__)

_RISK_RANK = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def _find_sample_dir() -> Path:
    candidates = [
        Path("/app/sample_data/demo"),
        Path(__file__).resolve().parents[3] / "sample_data" / "demo",
        Path(__file__).resolve().parents[2] / "sample_data" / "demo",
    ]
    for p in candidates:
        if (p / "expected_results.json").exists():
            return p
    raise FileNotFoundError("Could not locate sample_data/demo/expected_results.json")


def run_single_scenario(scenario: dict[str, Any], demo_dir: Path | None = None) -> dict[str, Any]:
    """Run one demo workbook end-to-end inside an isolated SQLite database."""
    d_dir = demo_dir or _find_sample_dir()
    filename = scenario["file"]
    filepath = d_dir / filename
    expected_risk = scenario["expected_risk"]
    expected_signals = list(scenario.get("expected_signals", []))

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    prev_override = fastapi_app.dependency_overrides.get(get_db)
    fastapi_app.dependency_overrides[get_db] = _override_get_db

    try:
        token = create_access_token({"sub": "validator@tenderguard.gov", "name": "Scenario Validator", "role": "admin"})
        headers = {"Authorization": f"Bearer {token}"}

        with TestClient(fastapi_app) as client:
            with open(filepath, "rb") as f:
                resp = client.post(
                    "/api/v1/ingest/excel?sheet=multi_sheet",
                    headers=headers,
                    files={"file": (filename, f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                )

        if resp.status_code != 200:
            return {
                "file": filename,
                "passed": False,
                "expected_risk": expected_risk,
                "actual_risk": "ingest_error",
                "expected_signals": expected_signals,
                "actual_signals": [],
                "error": f"Ingest HTTP {resp.status_code}: {resp.text[:300]}",
            }

        ingest_data = resp.json()
        db = TestingSessionLocal()
        try:
            quarantined_rows = db.query(QuarantineRecord).count()
            tenders = (
                db.query(Tender)
                .order_by(Tender.published_date.asc().nullslast(), Tender.id.asc())
                .all()
            )

            # Quarantine validation scenario (09_Invalid_Records.xlsx)
            accepted_tenders = int(ingest_data.get("accepted_tenders", 0))
            accepted_vendors = int(ingest_data.get("accepted_vendors", 0))
            accepted_bids = int(ingest_data.get("accepted_bids", 0))
            accepted_relationships = int(ingest_data.get("accepted_relationships", 0))
            total_accepted = accepted_tenders + accepted_vendors + accepted_bids + accepted_relationships
            total_quarantined = int(ingest_data.get("quarantined_rows", quarantined_rows))

            if expected_risk == "quarantined":
                passed = quarantined_rows > 0 and len(tenders) == 0
                return {
                    "file": filename,
                    "passed": passed,
                    "severity_exact_match": passed,
                    "false_positive_passed": len(tenders) == 0,
                    "expected_risk": expected_risk,
                    "actual_risk": "quarantined" if quarantined_rows > 0 else "accepted",
                    "expected_signals": expected_signals,
                    "actual_signals": ["quarantine_validation"] if quarantined_rows > 0 else [],
                    "quarantined_rows": quarantined_rows,
                    "tenders_imported": len(tenders),
                    "ingest_summary": {
                        "accepted": total_accepted,
                        "accepted_tenders": accepted_tenders,
                        "accepted_vendors": accepted_vendors,
                        "accepted_bids": accepted_bids,
                        "accepted_relationships": accepted_relationships,
                        "quarantined": total_quarantined,
                    },
                    "notes": scenario.get("notes", ""),
                }

            # Score every tender chronologically using the real scoring pipeline
            assessments: list[RiskAssessment] = []
            for t in tenders:
                ra = score_tender(t.id, db)
                if ra:
                    assessments.append(ra)

            if not assessments:
                return {
                    "file": filename,
                    "passed": False,
                    "severity_exact_match": False,
                    "false_positive_passed": False,
                    "expected_risk": expected_risk,
                    "actual_risk": "no_tenders_scored",
                    "expected_signals": expected_signals,
                    "actual_signals": [],
                    "tenders_imported": len(tenders),
                    "quarantined_rows": quarantined_rows,
                    "error": "No tenders were imported or scored.",
                }

            # Deterministic target tender selection (never uses expected_risk!)
            target_title = scenario.get("target_tender_title")
            if target_title:
                matched = [
                    r for r, t in zip(assessments, tenders)
                    if t.title == target_title
                ]
                if not matched:
                    # FAIL: Target tender not found - prevents testing wrong tender
                    return {
                        "file": filename,
                        "passed": False,
                        "severity_exact_match": False,
                        "false_positive_passed": False,
                        "expected_risk": expected_risk,
                        "actual_risk": "target_not_found",
                        "expected_signals": expected_signals,
                        "actual_signals": [],
                        "tenders_imported": len(tenders),
                        "quarantined_rows": quarantined_rows,
                        "error": f"Target tender '{target_title}' not found in imported tenders. Available: {[t.title for t in tenders]}",
                    }
                target_ra = matched[0]
            else:
                # Single-tender workbooks -> assessments[0]; multi-tender chronological sequences -> assessments[-1]
                target_ra = assessments[-1]

            expl = json.loads(target_ra.explanation_json or "{}")
            actual_risk = expl.get("risk_category", "unknown")
            sub_scores = expl.get("sub_scores", {}) or {}
            actual_signals = [
                k for k, v in sub_scores.items()
                if v is not None and float(v) >= FLAG_THRESHOLD
            ]
            if expl.get("data_completeness", {}).get("insufficient_data"):
                actual_signals = ["insufficient_data"]

            severity_exact_match = actual_risk == expected_risk
            if expected_risk == "insufficient_data":
                risk_match = actual_risk == "insufficient_data"
                false_positive_passed = True
            elif expected_risk == "low":
                risk_match = actual_risk == "low"
                false_positive_passed = (actual_risk == "low" and len(actual_signals) == 0 and len(expl.get("investigation_alerts", [])) == 0)
            else:
                allowed = scenario.get("allowed_risk_tiers")
                if allowed:
                    risk_match = actual_risk in allowed
                else:
                    risk_match = _RISK_RANK.get(actual_risk, 0) >= _RISK_RANK.get(expected_risk, 0)
                false_positive_passed = True

            signals_match = all(sig in actual_signals for sig in expected_signals)
            if expected_risk == "low" and not expected_signals:
                signals_match = len(actual_signals) == 0

            passed = bool(risk_match and signals_match and false_positive_passed)
            return {
                "file": filename,
                "passed": passed,
                "severity_exact_match": severity_exact_match,
                "false_positive_passed": false_positive_passed,
                "expected_risk": expected_risk,
                "actual_risk": actual_risk,
                "expected_signals": expected_signals,
                "actual_signals": actual_signals,
                "composite_score": expl.get("composite_score"),
                "ml_model_score": expl.get("ml_model_score"),
                "statistical_risk_score": expl.get("statistical_risk_score"),
                "graph_risk_score": expl.get("graph_risk_score"),
                "sub_scores": sub_scores,
                "alerts_count": len(expl.get("investigation_alerts", [])),
                "tenders_imported": len(tenders),
                "quarantined_rows": quarantined_rows,
                "ingest_summary": {
                    "accepted": total_accepted,
                    "accepted_tenders": accepted_tenders,
                    "accepted_vendors": accepted_vendors,
                    "accepted_bids": accepted_bids,
                    "accepted_relationships": accepted_relationships,
                    "quarantined": total_quarantined,
                },
                "notes": scenario.get("notes", ""),
            }
        finally:
            db.close()
    finally:
        if prev_override is not None:
            fastapi_app.dependency_overrides[get_db] = prev_override
        else:
            fastapi_app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def run_all_scenarios(save_report: bool = True) -> dict[str, Any]:
    """Run all 10 demonstration scenarios and optionally persist the validation report."""
    demo_dir = _find_sample_dir()
    with open(demo_dir / "expected_results.json", "r", encoding="utf-8") as f:
        expected_doc = json.load(f)

    results = [run_single_scenario(sc, demo_dir=demo_dir) for sc in expected_doc.get("scenarios", [])]
    passed_count = sum(1 for r in results if r.get("passed"))
    exact_sev_count = sum(1 for r in results if r.get("severity_exact_match"))
    fp_passed_count = sum(1 for r in results if r.get("false_positive_passed", True))
    total_count = len(results)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_scenarios": total_count,
        "passed_scenarios": passed_count,
        "failed_scenarios": total_count - passed_count,
        "pass_rate": round(passed_count / max(1, total_count), 4),
        "severity_exact_accuracy": round(exact_sev_count / max(1, total_count), 4),
        "false_positive_checks_passed": fp_passed_count,
        "scenarios": results,
    }

    if save_report:
        report_path = Path(__file__).resolve().parents[2] / "ml" / "scenario_validation_report.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        logger.info("Saved scenario validation report -> %s (%d/%d passed)", report_path, passed_count, total_count)

    return report
