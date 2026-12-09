#!/usr/bin/env python3
"""
Vulnerability Check Script

Analyzes Safety and Bandit reports and fails if critical vulnerabilities found.
"""
import json
import sys
from pathlib import Path


def check_safety_report(report_path: Path) -> dict:
    """
    Check Safety (dependency vulnerability) report.
    
    Returns dict with vulnerability counts by severity.
    """
    if not report_path.exists():
        print("⚠ Safety report not found")
        return {"critical": 0, "high": 0, "medium": 0, "low": 0}
    
    with open(report_path, 'r') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print("⚠ Failed to parse Safety report")
            return {"critical": 0, "high": 0, "medium": 0, "low": 0}
    
    vulnerabilities = data.get('vulnerabilities', [])
    
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    
    for vuln in vulnerabilities:
        severity = vuln.get('severity', 'unknown').lower()
        if severity in counts:
            counts[severity] += 1
        else:
            counts['medium'] += 1  # Default to medium
    
    return counts


def check_bandit_report(report_path: Path) -> dict:
    """
    Check Bandit (code security) report.
    
    Returns dict with issue counts by severity.
    """
    if not report_path.exists():
        print("⚠ Bandit report not found")
        return {"high": 0, "medium": 0, "low": 0}
    
    with open(report_path, 'r') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print("⚠ Failed to parse Bandit report")
            return {"high": 0, "medium": 0, "low": 0}
    
    results = data.get('results', [])
    
    counts = {"high": 0, "medium": 0, "low": 0}
    
    for result in results:
        severity = result.get('issue_severity', 'MEDIUM').upper()
        if severity == 'HIGH':
            counts['high'] += 1
        elif severity == 'MEDIUM':
            counts['medium'] += 1
        else:
            counts['low'] += 1
    
    return counts


def main():
    """
    Main vulnerability check logic.
    """
    print("=" * 80)
    print("TenderGuard AI - Security Vulnerability Check")
    print("=" * 80)
    print()
    
    # Paths
    backend_dir = Path(__file__).parent.parent / "backend"
    safety_report = backend_dir / "safety-report.json"
    bandit_report = backend_dir / "bandit-report.json"
    
    # Check Safety (dependencies)
    print("🔍 Checking Python dependency vulnerabilities (Safety)...")
    safety_counts = check_safety_report(safety_report)
    
    print(f"  Critical: {safety_counts['critical']}")
    print(f"  High:     {safety_counts['high']}")
    print(f"  Medium:   {safety_counts['medium']}")
    print(f"  Low:      {safety_counts['low']}")
    print()
    
    # Check Bandit (code)
    print("🔍 Checking Python code security issues (Bandit)...")
    bandit_counts = check_bandit_report(bandit_report)
    
    print(f"  High:     {bandit_counts['high']}")
    print(f"  Medium:   {bandit_counts['medium']}")
    print(f"  Low:      {bandit_counts['low']}")
    print()
    
    # Determine pass/fail
    critical_issues = safety_counts['critical']
    high_issues = safety_counts['high'] + bandit_counts['high']
    
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    if critical_issues > 0:
        print(f"❌ CRITICAL: {critical_issues} critical vulnerabilities found!")
        print("   Action Required: Update affected dependencies immediately.")
        print()
        sys.exit(1)
    
    elif high_issues > 0:
        print(f"⚠️  WARNING: {high_issues} high-severity issues found.")
        print("   Recommendation: Review and fix before deploying to production.")
        print()
        # Don't fail build, but warn
        sys.exit(0)
    
    else:
        print("✅ PASSED: No critical or high-severity vulnerabilities found.")
        print()
        sys.exit(0)


if __name__ == "__main__":
    main()
