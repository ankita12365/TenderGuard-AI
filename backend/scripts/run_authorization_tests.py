#!/usr/bin/env python3
"""
Authorization Test Runner

Runs authorization test suite and generates security report.
"""
import sys
import subprocess
import json
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def run_tests():
    """
    Run authorization tests with pytest and capture results.
    """
    print("=" * 80)
    print("TenderGuard AI - Authorization Test Suite")
    print("=" * 80)
    print(f"Started: {datetime.now().isoformat()}")
    print()
    
    # Run pytest with JSON report
    cmd = [
        "pytest",
        "tests/test_authorization.py",
        "-v",
        "--tb=short",
        "--json-report",
        "--json-report-file=test_reports/authorization_report.json"
    ]
    
    try:
        result = subprocess.run(
            cmd,
            cwd=Path(__file__).parent.parent,
            capture_output=True,
            text=True
        )
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        print()
        print("=" * 80)
        print(f"Completed: {datetime.now().isoformat()}")
        print(f"Exit Code: {result.returncode}")
        print("=" * 80)
        
        # Generate summary report
        generate_summary_report()
        
        return result.returncode
    
    except FileNotFoundError:
        print("ERROR: pytest not found. Install with: pip install pytest pytest-json-report")
        return 1


def generate_summary_report():
    """
    Generate human-readable summary from test results.
    """
    report_file = Path(__file__).parent.parent / "test_reports" / "authorization_report.json"
    
    if not report_file.exists():
        print("Warning: JSON report not found")
        return
    
    with open(report_file, 'r') as f:
        data = json.load(f)
    
    summary = data.get('summary', {})
    tests = data.get('tests', [])
    
    print()
    print("=" * 80)
    print("AUTHORIZATION TEST SUMMARY")
    print("=" * 80)
    print()
    
    print(f"Total Tests:  {summary.get('total', 0)}")
    print(f"Passed:       {summary.get('passed', 0)} ✓")
    print(f"Failed:       {summary.get('failed', 0)} ✗")
    print(f"Skipped:      {summary.get('skipped', 0)} ⊘")
    print()
    
    # Group by test class
    test_classes = {}
    for test in tests:
        class_name = test.get('nodeid', '').split('::')[1] if '::' in test.get('nodeid', '') else 'Unknown'
        if class_name not in test_classes:
            test_classes[class_name] = {'passed': 0, 'failed': 0, 'skipped': 0}
        
        outcome = test.get('outcome', 'unknown')
        if outcome == 'passed':
            test_classes[class_name]['passed'] += 1
        elif outcome == 'failed':
            test_classes[class_name]['failed'] += 1
        elif outcome == 'skipped':
            test_classes[class_name]['skipped'] += 1
    
    print("Results by Test Class:")
    print("-" * 80)
    for class_name, results in sorted(test_classes.items()):
        total = sum(results.values())
        pass_rate = (results['passed'] / total * 100) if total > 0 else 0
        status = "✓ PASS" if results['failed'] == 0 else "✗ FAIL"
        
        print(f"{class_name:50} {status:8} ({results['passed']}/{total}) {pass_rate:.0f}%")
    
    print()
    
    # List failed tests
    failed_tests = [t for t in tests if t.get('outcome') == 'failed']
    if failed_tests:
        print("FAILED TESTS:")
        print("-" * 80)
        for test in failed_tests:
            print(f"✗ {test.get('nodeid', 'Unknown')}")
            if 'call' in test and 'longrepr' in test['call']:
                print(f"  {test['call']['longrepr'][:200]}")
        print()
    
    # Security recommendations
    print("SECURITY RECOMMENDATIONS:")
    print("-" * 80)
    if summary.get('failed', 0) > 0:
        print("⚠ CRITICAL: Failed authorization tests indicate access control vulnerabilities!")
        print("  Action Required: Review and fix failed tests before deploying to production.")
    elif summary.get('passed', 0) == summary.get('total', 0):
        print("✓ All authorization tests passed. Access controls are properly enforced.")
    
    print()
    print(f"Detailed report: {report_file}")
    print("=" * 80)


if __name__ == "__main__":
    exit_code = run_tests()
    sys.exit(exit_code)
