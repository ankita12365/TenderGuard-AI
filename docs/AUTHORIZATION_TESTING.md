# Authorization Testing Guide

## Overview

Comprehensive test suite for verifying access control enforcement across all TenderGuard AI endpoints. Tests actual API requests with different user roles to ensure proper authorization.

---

## Test Coverage

### User Roles

| Role | Permissions | Test Coverage |
|------|-------------|---------------|
| **Administrator** | Full access to all operations | ✓ All endpoints |
| **Analyst** | Read all, write operational data | ✓ CRUD tenders, vendors, bids, ingest data |
| **Viewer** | Read-only access | ✓ View tenders, vendors, audit logs |
| **Anonymous** | No access | ✓ All endpoints return 401 |

---

## Access Control Matrix

### Tender Endpoints

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| `/tenders` | GET | ✓ | ✓ | ✓ | ✗ |
| `/tenders` | POST | ✓ | ✓ | ✗ | ✗ |
| `/tenders/{id}` | GET | ✓ | ✓ | ✓ | ✗ |
| `/tenders/{id}` | PUT | ✓ | ✓ | ✗ | ✗ |
| `/tenders/{id}` | DELETE | ✓ | ✗ | ✗ | ✗ |

### Vendor Endpoints

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| `/vendors` | GET | ✓ | ✓ | ✓ | ✗ |
| `/vendors` | POST | ✓ | ✓ | ✗ | ✗ |
| `/vendors/{id}` | GET | ✓ | ✓ | ✓ | ✗ |
| `/vendors/{id}` | PUT | ✓ | ✓ | ✗ | ✗ |
| `/vendors/{id}` | DELETE | ✓ | ✗ | ✗ | ✗ |

### Audit Endpoints

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| `/audit/ledger` | GET | ✓ | ✓ | ✓ | ✗ |
| `/audit/verify` | POST | ✓ | ✓ | ✓ | ✗ |
| `/audit/simulate-tamper` | POST | ✓ | ✗ | ✗ | ✗ |
| `/audit/repair` | POST | ✓ | ✗ | ✗ | ✗ |
| `/audit/checkpoint/export` | POST | ✓ | ✗ | ✗ | ✗ |
| `/audit/checkpoint/list` | GET | ✓ | ✓ | ✓ | ✗ |
| `/audit/checkpoint/verify` | POST | ✓ | ✓ | ✓ | ✗ |
| `/audit/checkpoint/compare` | POST | ✓ | ✓ | ✓ | ✗ |

### Ingestion Endpoints

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| `/ingest/csv` | POST | ✓ | ✓ | ✗ | ✗ |
| `/ingest/excel` | POST | ✓ | ✓ | ✗ | ✗ |
| `/ingest/preview` | POST | ✓ | ✓ | ✓ | ✗ |
| `/ingest/history` | GET | ✓ | ✓ | ✓ | ✗ |
| `/ingest/history/{id}/rollback` | DELETE | ✓ | ✗ | ✗ | ✗ |

### User Management Endpoints

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| `/users` | GET | ✓ | ✗ | ✗ | ✗ |
| `/users` | POST | ✓ | ✗ | ✗ | ✗ |
| `/users/{id}` | GET | ✓ | Self | Self | ✗ |
| `/users/{id}` | PUT | ✓ | Self | Self | ✗ |
| `/users/{id}` | DELETE | ✓ | ✗ | ✗ | ✗ |

### Quarantine Endpoints

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| `/quarantine` | GET | ✓ | ✓ | ✓ | ✗ |
| `/quarantine/{id}` | GET | ✓ | ✓ | ✓ | ✗ |
| `/quarantine/{id}/release` | POST | ✓ | ✓ | ✗ | ✗ |
| `/quarantine/{id}` | DELETE | ✓ | ✗ | ✗ | ✗ |

---

## Running Tests

### Prerequisites

```bash
pip install pytest pytest-json-report
```

### Run All Authorization Tests

```bash
cd backend
python scripts/run_authorization_tests.py
```

### Run Specific Test Class

```bash
pytest tests/test_authorization.py::TestTenderEndpoints -v
```

### Run with Coverage

```bash
pytest tests/test_authorization.py --cov=app.api --cov-report=html
```

---

## Test Structure

### Test Files

- `tests/test_authorization.py` - Main authorization test suite
- `scripts/run_authorization_tests.py` - Test runner with reporting

### Test Classes

```python
class TestTenderEndpoints:
    """Test tender endpoints authorization."""
    - test_list_tenders_authenticated()
    - test_list_tenders_unauthenticated()
    - test_create_tender_admin_analyst()
    - test_create_tender_viewer_forbidden()
    - test_delete_tender_admin_only()

class TestAuditEndpoints:
    """Test audit endpoints authorization."""
    - test_get_ledger_authenticated()
    - test_verify_chain_authenticated()
    - test_simulate_tamper_admin_only()
    - test_repair_chain_admin_only()

class TestCheckpointEndpoints:
    """Test audit checkpoint endpoints authorization."""
    - test_export_checkpoint_admin_only()
    - test_list_checkpoints_authenticated()

class TestIngestEndpoints:
    """Test data ingestion endpoints authorization."""
    - test_ingest_csv_admin_analyst()
    - test_ingest_csv_viewer_forbidden()
    - test_rollback_admin_only()

class TestUserManagement:
    """Test user management endpoints authorization."""
    - test_list_users_admin_only()
    - test_create_user_admin_only()

class TestQuarantineEndpoints:
    """Test quarantine endpoints authorization."""
    - test_list_quarantine_authenticated()
    - test_release_quarantine_admin_analyst()
    - test_delete_quarantine_admin_only()

class TestHorizontalPrivilegeEscalation:
    """Test for horizontal privilege escalation vulnerabilities."""
    - test_cannot_access_other_user_data()

class TestTokenValidation:
    """Test token validation and expiration."""
    - test_invalid_token()
    - test_malformed_token()
    - test_missing_bearer_prefix()
```

---

## Test Fixtures

### User Tokens

```python
@pytest.fixture
def admin_token(db: Session) -> str:
    """Create admin user and return JWT token."""
    user = User(email="admin@test.com", role="administrator")
    db.add(user)
    db.commit()
    return create_access_token({"sub": user.email, "role": user.role})

@pytest.fixture
def analyst_token(db: Session) -> str:
    """Create analyst user and return JWT token."""
    # Similar to admin_token but with role="analyst"

@pytest.fixture
def viewer_token(db: Session) -> str:
    """Create viewer user and return JWT token."""
    # Similar to admin_token but with role="viewer"
```

---

## Expected Test Output

### Passing Tests

```
tests/test_authorization.py::TestTenderEndpoints::test_list_tenders_authenticated PASSED
tests/test_authorization.py::TestTenderEndpoints::test_list_tenders_unauthenticated PASSED
tests/test_authorization.py::TestTenderEndpoints::test_create_tender_admin_analyst PASSED
tests/test_authorization.py::TestTenderEndpoints::test_create_tender_viewer_forbidden PASSED
tests/test_authorization.py::TestTenderEndpoints::test_delete_tender_admin_only PASSED
...

================================ 45 passed in 2.34s ================================
```

### Summary Report

```
================================================================================
AUTHORIZATION TEST SUMMARY
================================================================================

Total Tests:  45
Passed:       45 ✓
Failed:       0 ✗
Skipped:      0 ⊘

Results by Test Class:
--------------------------------------------------------------------------------
TestTenderEndpoints                                     ✓ PASS   (5/5) 100%
TestAuditEndpoints                                      ✓ PASS   (4/4) 100%
TestCheckpointEndpoints                                 ✓ PASS   (2/2) 100%
TestIngestEndpoints                                     ✓ PASS   (3/3) 100%
TestUserManagement                                      ✓ PASS   (2/2) 100%
TestQuarantineEndpoints                                 ✓ PASS   (3/3) 100%
TestHorizontalPrivilegeEscalation                       ✓ PASS   (1/1) 100%
TestTokenValidation                                     ✓ PASS   (3/3) 100%

SECURITY RECOMMENDATIONS:
--------------------------------------------------------------------------------
✓ All authorization tests passed. Access controls are properly enforced.
================================================================================
```

---

## Common Issues

### Issue: Tests fail with 500 Internal Server Error

**Cause:** Database not initialized or missing tables

**Solution:**
```bash
cd backend
alembic upgrade head
```

---

### Issue: Tests fail with "Invalid token"

**Cause:** JWT_SECRET_KEY not set or token creation failing

**Solution:**
```bash
export JWT_SECRET_KEY="your_secret_key_here"
# Or set in .env file
```

---

### Issue: Tests pass but endpoints still accessible

**Cause:** Middleware not enforcing authorization

**Solution:** Check that `get_current_user` / `require_admin` dependencies are applied to endpoints

---

## CI/CD Integration

### GitHub Actions

```yaml
name: Authorization Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          cd backend
          pip install -r requirements.txt
          pip install pytest pytest-json-report
      
      - name: Run authorization tests
        run: |
          cd backend
          python scripts/run_authorization_tests.py
      
      - name: Upload test results
        if: always()
        uses: actions/upload-artifact@v3
        with:
          name: authorization-test-results
          path: backend/test_reports/
```

---

## Security Best Practices

### 1. Test with Real Tokens

✅ **DO:** Use actual JWT tokens created by `create_access_token()`  
❌ **DON'T:** Mock authorization checks in tests

### 2. Test All HTTP Methods

✅ **DO:** Test GET, POST, PUT, DELETE separately  
❌ **DON'T:** Assume authorization is consistent across methods

### 3. Test Edge Cases

✅ **DO:** Test malformed tokens, expired tokens, missing tokens  
❌ **DON'T:** Only test happy paths

### 4. Test Horizontal Privilege Escalation

✅ **DO:** Verify users can't access other users' data  
❌ **DON'T:** Only test vertical privilege escalation (role-based)

### 5. Test in Isolation

✅ **DO:** Use test database, clean state between tests  
❌ **DON'T:** Test against production database

---

## Maintenance

### Adding New Endpoints

When adding new endpoints, update:

1. Access control matrix in this document
2. Test cases in `test_authorization.py`
3. Expected access in endpoint docstring

### Changing Roles

When changing role permissions:

1. Update access control matrix
2. Update test assertions
3. Update endpoint decorators (`@require_admin`, etc.)
4. Re-run full test suite

---

## Compliance

### SOC 2

- Authorization tests provide evidence of access control testing
- Test results serve as audit trail
- Regular execution demonstrates ongoing monitoring

### ISO 27001

- Satisfies A.9.4 (System and application access control)
- Documents access control policy enforcement
- Provides evidence of testing procedures

### PCI DSS

- Requirement 7.1: Limit access to system components
- Requirement 7.2: Establish access control system
- Tests demonstrate compliance

---

## References

- [OWASP Testing Guide - Authorization](https://owasp.org/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/)
- [NIST SP 800-53 - Access Control](https://csrc.nist.gov/publications/detail/sp/800-53/rev-5/final)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)

---

**Document Version:** 1.0  
**Last Updated:** August 31, 2026  
**Security Classification:** Internal Use
