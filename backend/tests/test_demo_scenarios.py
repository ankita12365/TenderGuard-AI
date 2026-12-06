"""
Automated Integration Tests for all 10 Demonstration Workbooks in sample_data/demo/.

Each workbook is imported into a fresh isolated database via the real multi-sheet
ingestion endpoint and scored through the real scoring pipeline.
"""
from __future__ import annotations

import json

import pytest

from app.services.scenario_validator import _find_sample_dir, run_all_scenarios, run_single_scenario

_DEMO_DIR = _find_sample_dir()
with open(_DEMO_DIR / "expected_results.json", "r", encoding="utf-8") as _f:
    _SCENARIOS = json.load(_f)["scenarios"]


@pytest.mark.parametrize("scenario", _SCENARIOS, ids=[s["file"] for s in _SCENARIOS])
def test_demo_scenario(scenario: dict):
    res = run_single_scenario(scenario, demo_dir=_DEMO_DIR)
    assert res["passed"], (
        f"Scenario {scenario['file']} failed: "
        f"expected_risk={res['expected_risk']} actual_risk={res['actual_risk']} | "
        f"expected_signals={res['expected_signals']} actual_signals={res['actual_signals']} | "
        f"sub_scores={res.get('sub_scores')} error={res.get('error')}"
    )


def test_generate_scenario_validation_report():
    report = run_all_scenarios(save_report=True)
    assert report["total_scenarios"] == 10
    assert report["passed_scenarios"] == 10
