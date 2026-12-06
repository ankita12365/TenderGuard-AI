#!/usr/bin/env python3
"""
Authorization Audit Script - TenderGuard AI

Scans all API endpoints to verify proper authorization is configured.
Reports any endpoints missing authentication/authorization dependencies.

Usage:
    python scripts/audit_authorization.py
"""
import ast
import sys
from pathlib import Path
from typing import Dict, List, Set

# Color codes for terminal output
RED = '\033[91m'
GREEN = '\033[92m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

ENDPOINTS_DIR = Path(__file__).parent.parent / "app" / "api" / "endpoints"

# Public endpoints that don't require auth
PUBLIC_ENDPOINTS = {
    "/health",
    "/health/db",
    "/auth/login",
    "/docs",
    "/openapi.json",
}

# Admin-only operations
ADMIN_ONLY_OPERATIONS = {
    "POST /auth/users",
    "POST /ingest/csv",
    "POST /ingest/excel",
    "POST /ingest/preview",
    "POST /audit/simulate-tamper",
    "POST /audit/repair",
}


class EndpointInfo:
    def __init__(self, method: str, path: str, file: str, line: int):
        self.method = method
        self.path = path
        self.file = file
        self.line = line
        self.has_auth = False
        self.has_admin_check = False
        self.depends_params: List[str] = []


def extract_endpoints(file_path: Path) -> List[EndpointInfo]:
    """Parse Python file to extract endpoint definitions and their dependencies."""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    try:
        tree = ast.parse(content)
    except SyntaxError:
        print(f"{YELLOW}Warning: Could not parse {file_path}{RESET}")
        return []
    
    endpoints = []
    
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            # Look for @router.METHOD decorators
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call):
                    if hasattr(decorator.func, 'attr') and hasattr(decorator.func, 'value'):
                        if hasattr(decorator.func.value, 'id') and decorator.func.value.id == 'router':
                            method = decorator.func.attr.upper()
                            
                            # Extract path from decorator arguments
                            path = ""
                            if decorator.args:
                                if isinstance(decorator.args[0], ast.Constant):
                                    path = decorator.args[0].value
                                elif isinstance(decorator.args[0], ast.Str):
                                    path = decorator.args[0].s
                            
                            endpoint = EndpointInfo(
                                method=method,
                                path=path,
                                file=file_path.name,
                                line=node.lineno
                            )
                            
                            # Check function parameters for Depends()
                            for arg in node.args.args:
                                if arg.annotation and isinstance(arg.annotation, ast.Call):
                                    if hasattr(arg.annotation.func, 'id'):
                                        if arg.annotation.func.id == 'Depends':
                                            # Extract the dependency
                                            if arg.annotation.args:
                                                dep_node = arg.annotation.args[0]
                                                if hasattr(dep_node, 'id'):
                                                    dep_name = dep_node.id
                                                    endpoint.depends_params.append(dep_name)
                                                    
                                                    if dep_name in ('get_current_user', 'get_optional_current_user'):
                                                        endpoint.has_auth = True
                                                    if dep_name in ('require_admin', 'require_auditor'):
                                                        endpoint.has_admin_check = True
                            
                            endpoints.append(endpoint)
    
    return endpoints


def audit_authorization() -> Dict[str, List[str]]:
    """Audit all endpoints for proper authorization."""
    results = {
        'ok': [],
        'missing_auth': [],
        'should_be_admin': [],
        'warnings': []
    }
    
    all_endpoints = []
    
    # Scan all endpoint files
    for file_path in ENDPOINTS_DIR.glob("*.py"):
        if file_path.name == "__init__.py":
            continue
        
        endpoints = extract_endpoints(file_path)
        all_endpoints.extend(endpoints)
    
    # Analyze each endpoint
    for ep in all_endpoints:
        full_path = ep.path
        full_route = f"{ep.method} {full_path}"
        location = f"{ep.file}:{ep.line}"
        
        # Check if it's a public endpoint
        is_public = any(pub in full_path for pub in PUBLIC_ENDPOINTS)
        
        if is_public:
            results['ok'].append(f"{GREEN}✓{RESET} {full_route:40} (public) - {location}")
            continue
        
        # Check if it has authentication
        if not ep.has_auth and not ep.has_admin_check:
            results['missing_auth'].append(
                f"{RED}✗{RESET} {full_route:40} MISSING AUTH - {location}"
            )
            continue
        
        # Check if admin-only operations have admin check
        if full_route in ADMIN_ONLY_OPERATIONS and not ep.has_admin_check:
            results['should_be_admin'].append(
                f"{YELLOW}⚠{RESET} {full_route:40} should use require_admin - {location}"
            )
            continue
        
        # Properly protected
        auth_type = "admin" if ep.has_admin_check else "authenticated"
        results['ok'].append(f"{GREEN}✓{RESET} {full_route:40} ({auth_type}) - {location}")
    
    return results


def main():
    """Run authorization audit and display results."""
    print(f"\n{BLUE}{'=' * 80}{RESET}")
    print(f"{BLUE}TenderGuard AI - Authorization Audit{RESET}")
    print(f"{BLUE}{'=' * 80}{RESET}\n")
    
    results = audit_authorization()
    
    # Display properly protected endpoints
    if results['ok']:
        print(f"{GREEN}Properly Protected Endpoints:{RESET}")
        for msg in results['ok']:
            print(f"  {msg}")
        print()
    
    # Display warnings
    if results['should_be_admin']:
        print(f"{YELLOW}Warnings - Should Be Admin-Only:{RESET}")
        for msg in results['should_be_admin']:
            print(f"  {msg}")
        print()
    
    # Display missing auth
    if results['missing_auth']:
        print(f"{RED}SECURITY ISSUES - Missing Authentication:{RESET}")
        for msg in results['missing_auth']:
            print(f"  {msg}")
        print()
    
    # Summary
    total = len(results['ok']) + len(results['should_be_admin']) + len(results['missing_auth'])
    print(f"{BLUE}{'=' * 80}{RESET}")
    print(f"Total Endpoints: {total}")
    print(f"{GREEN}Properly Protected: {len(results['ok'])}{RESET}")
    print(f"{YELLOW}Warnings: {len(results['should_be_admin'])}{RESET}")
    print(f"{RED}Missing Auth: {len(results['missing_auth'])}{RESET}")
    print(f"{BLUE}{'=' * 80}{RESET}\n")
    
    # Exit with error if issues found
    if results['missing_auth']:
        print(f"{RED}FAILED: Security issues detected. Fix missing authentication before deployment.{RESET}\n")
        sys.exit(1)
    elif results['should_be_admin']:
        print(f"{YELLOW}WARNING: Some endpoints should be admin-only. Review before production deployment.{RESET}\n")
        sys.exit(0)
    else:
        print(f"{GREEN}SUCCESS: All endpoints properly protected.{RESET}\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
