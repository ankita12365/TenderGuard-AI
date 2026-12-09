#!/usr/bin/env python3
"""
Local Security Scan Script

Runs Safety and Bandit scans locally and generates report.
"""
import subprocess
import sys
from pathlib import Path
from datetime import datetime


def run_command(cmd: list, description: str) -> tuple:
    """
    Run command and return (success, output).
    """
    print(f"\n{'=' * 80}")
    print(f"Running: {description}")
    print(f"{'=' * 80}\n")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent
        )
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        return (result.returncode == 0, result.stdout)
    
    except FileNotFoundError:
        print(f"❌ ERROR: Command not found: {cmd[0]}")
        print(f"   Install with: pip install {cmd[0]}")
        return (False, "")


def main():
    """
    Main security scan orchestration.
    """
    print("=" * 80)
    print("TenderGuard AI - Local Security Scan")
    print(f"Started: {datetime.now().isoformat()}")
    print("=" * 80)
    
    # Check if tools are installed
    print("\n🔧 Checking prerequisites...")
    
    tools_installed = True
    for tool in ["safety", "bandit"]:
        try:
            subprocess.run([tool, "--version"], capture_output=True, check=True)
            print(f"  ✓ {tool} installed")
        except (subprocess.CalledProcessError, FileNotFoundError):
            print(f"  ✗ {tool} not installed")
            tools_installed = False
    
    if not tools_installed:
        print("\n❌ Missing tools. Install with:")
        print("   pip install safety bandit")
        sys.exit(1)
    
    results = {}
    
    # Run Safety
    safety_success, safety_output = run_command(
        ["safety", "check", "--json"],
        "Safety - Python Dependency Vulnerability Scan"
    )
    results['safety'] = safety_success
    
    # Save Safety report
    safety_report = Path(__file__).parent.parent / "safety-report.json"
    with open(safety_report, 'w') as f:
        f.write(safety_output)
    print(f"\n📄 Safety report saved: {safety_report}")
    
    # Run Bandit
    bandit_success, bandit_output = run_command(
        ["bandit", "-r", "app/", "-f", "json"],
        "Bandit - Python Code Security Scan"
    )
    results['bandit'] = bandit_success
    
    # Save Bandit report
    bandit_report = Path(__file__).parent.parent / "bandit-report.json"
    with open(bandit_report, 'w') as f:
        f.write(bandit_output)
    print(f"\n📄 Bandit report saved: {bandit_report}")
    
    # Run human-readable Bandit
    print(f"\n{'=' * 80}")
    print("Bandit Summary (Human Readable)")
    print(f"{'=' * 80}\n")
    
    subprocess.run(
        ["bandit", "-r", "app/", "-ll"],  # Only show high/low severity
        cwd=Path(__file__).parent.parent
    )
    
    # Summary
    print(f"\n{'=' * 80}")
    print("SCAN COMPLETE")
    print(f"{'=' * 80}\n")
    
    print("Results:")
    print(f"  Safety:  {'✓ PASS' if results['safety'] else '✗ VULNERABILITIES FOUND'}")
    print(f"  Bandit:  {'✓ PASS' if results['bandit'] else '✗ ISSUES FOUND'}")
    print()
    
    print("Reports generated:")
    print(f"  {safety_report}")
    print(f"  {bandit_report}")
    print()
    
    # Run vulnerability checker
    print("Running vulnerability checker...")
    checker_script = Path(__file__).parent.parent.parent / "scripts" / "check_vulnerabilities.py"
    
    if checker_script.exists():
        result = subprocess.run([sys.executable, str(checker_script)])
        sys.exit(result.returncode)
    else:
        print("⚠ Vulnerability checker script not found")
        sys.exit(1 if not all(results.values()) else 0)


if __name__ == "__main__":
    main()
