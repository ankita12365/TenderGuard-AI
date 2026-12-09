"""
Authorization Test Suite

Tests access control for all endpoints with different user roles.
Verifies proper enforcement of admin, analyst, and viewer permissions.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.core.database import get_db
from app.core.security import create_access_token
from app.models import User


# Test client
client = TestClient(app)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def admin_token(db: Session) -> str:
    """Create admin user and return JWT token."""
    user = User(
        email="admin@test.com",
        name="Test Admin",
        hashed_password="fake_hash",
        role="administrator"
    )
    db.add(user)
    db.commit()
    
    return create_access_token({"sub": user.email, "role": user.role})


@pytest.fixture
def analyst_token(db: Session) -> str:
    """Create analyst user and return JWT token."""
    user = User(
        email="analyst@test.com",
        name="Test Analyst",
        hashed_password="fake_hash",
        role="analyst"
    )
    db.add(user)
    db.commit()
    
    return create_access_token({"sub": user.email, "role": user.role})


@pytest.fixture
def viewer_token(db: Session) -> str:
    """Create viewer user and return JWT token."""
    user = User(
        email="viewer@test.com",
        name="Test Viewer",
        hashed_password="fake_hash",
        role="viewer"
    )
    db.add(user)
    db.commit()
    
    return create_access_token({"sub": user.email, "role": user.role})


@pytest.fixture
def no_token() -> None:
    """Represents unauthenticated request."""
    return None


# ============================================================================
# Access Control Matrix
# ============================================================================

"""
Expected Access Matrix:

| Endpoint | Method | Admin | Analyst | Viewer | Anonymous |
|----------|--------|-------|---------|--------|-----------|
| /tenders | GET | ✓ | ✓ | ✓ | ✗ |
| /tenders | POST | ✓ | ✓ | ✗ | ✗ |
| /tenders/{id} | GET | ✓ | ✓ | ✓ | ✗ |
| /tenders/{id} | PUT | ✓ | ✓ | ✗ | ✗ |
| /tenders/{id} | DELETE | ✓ | ✗ | ✗ | ✗ |
| /vendors | GET | ✓ | ✓ | ✓ | ✗ |
| /vendors | POST | ✓ | ✓ | ✗ | ✗ |
| /audit/ledger | GET | ✓ | ✓ | ✓ | ✗ |
| /audit/verify | POST | ✓ | ✓ | ✓ | ✗ |
| /audit/simulate-tamper | POST | ✓ | ✗ | ✗ | ✗ |
| /audit/repair | POST | ✓ | ✗ | ✗ | ✗ |
| /audit/checkpoint/export | POST | ✓ | ✗ | ✗ | ✗ |
| /audit/checkpoint/list | GET | ✓ | ✓ | ✓ | ✗ |
| /ingest/csv | POST | ✓ | ✓ | ✗ | ✗ |
| /ingest/excel | POST | ✓ | ✓ | ✗ | ✗ |
| /ingest/history/{id}/rollback | DELETE | ✓ | ✗ | ✗ | ✗ |
| /users | GET | ✓ | ✗ | ✗ | ✗ |
| /users | POST | ✓ | ✗ | ✗ | ✗ |
| /quarantine | GET | ✓ | ✓ | ✓ | ✗ |
| /quarantine/{id}/release | POST | ✓ | ✓ | ✗ | ✗ |
| /quarantine/{id} | DELETE | ✓ | ✗ | ✗ | ✗ |
"""


# ============================================================================
# Test Cases
# ============================================================================

class TestTenderEndpoints:
    """Test tender endpoints authorization."""
    
    def test_list_tenders_authenticated(self, admin_token, analyst_token, viewer_token):
        """All authenticated users can list tenders."""
        for token in [admin_token, analyst_token, viewer_token]:
            response = client.get(
                "/api/v1/tenders",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code in [200, 404], f"Failed with token: {token[:20]}"
    
    def test_list_tenders_unauthenticated(self):
        """Unauthenticated users cannot list tenders."""
        response = client.get("/api/v1/tenders")
        assert response.status_code == 401
    
    def test_create_tender_admin_analyst(self, admin_token, analyst_token):
        """Admin and analyst can create tenders."""
        tender_data = {
            "title": "Test Tender",
            "department": "Test Dept",
            "estimated_value": 1000000,
            "currency": "USD"
        }
        
        for token in [admin_token, analyst_token]:
            response = client.post(
                "/api/v1/tenders",
                json=tender_data,
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code in [200, 201], f"Failed with token: {token[:20]}"
    
    def test_create_tender_viewer_forbidden(self, viewer_token):
        """Viewers cannot create tenders."""
        tender_data = {
            "title": "Test Tender",
            "department": "Test Dept",
            "estimated_value": 1000000,
            "currency": "USD"
        }
        
        response = client.post(
            "/api/v1/tenders",
            json=tender_data,
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403
    
    def test_delete_tender_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can delete tenders."""
        # Admin can delete
        response = client.delete(
            "/api/v1/tenders/1",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 204, 404]
        
        # Analyst cannot delete
        response = client.delete(
            "/api/v1/tenders/1",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot delete
        response = client.delete(
            "/api/v1/tenders/1",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403


class TestAuditEndpoints:
    """Test audit endpoints authorization."""
    
    def test_get_ledger_authenticated(self, admin_token, analyst_token, viewer_token):
        """All authenticated users can view audit ledger."""
        for token in [admin_token, analyst_token, viewer_token]:
            response = client.get(
                "/api/v1/audit/ledger",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 200
    
    def test_get_ledger_unauthenticated(self):
        """Unauthenticated users cannot view audit ledger."""
        response = client.get("/api/v1/audit/ledger")
        assert response.status_code == 401
    
    def test_verify_chain_authenticated(self, admin_token, analyst_token, viewer_token):
        """All authenticated users can verify chain."""
        for token in [admin_token, analyst_token, viewer_token]:
            response = client.post(
                "/api/v1/audit/verify",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 200
    
    def test_simulate_tamper_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can simulate tampering."""
        # Admin can (but may be blocked by DEMO_MODE check)
        response = client.post(
            "/api/v1/audit/simulate-tamper",
            json={"block_id": 4},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 403]  # 403 if not DEMO_MODE
        
        # Analyst cannot
        response = client.post(
            "/api/v1/audit/simulate-tamper",
            json={"block_id": 4},
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.post(
            "/api/v1/audit/simulate-tamper",
            json={"block_id": 4},
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403
    
    def test_repair_chain_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can repair chain."""
        # Admin can (but may be blocked by DEMO_MODE check)
        response = client.post(
            "/api/v1/audit/repair",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 403]  # 403 if not DEMO_MODE
        
        # Analyst cannot
        response = client.post(
            "/api/v1/audit/repair",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.post(
            "/api/v1/audit/repair",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403


class TestCheckpointEndpoints:
    """Test audit checkpoint endpoints authorization."""
    
    def test_export_checkpoint_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can export checkpoints."""
        # Admin can
        response = client.post(
            "/api/v1/audit/checkpoint/export",
            json={"reason": "test"},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 500]  # 500 if filesystem issue
        
        # Analyst cannot
        response = client.post(
            "/api/v1/audit/checkpoint/export",
            json={"reason": "test"},
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.post(
            "/api/v1/audit/checkpoint/export",
            json={"reason": "test"},
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403
    
    def test_list_checkpoints_authenticated(self, admin_token, analyst_token, viewer_token):
        """All authenticated users can list checkpoints."""
        for token in [admin_token, analyst_token, viewer_token]:
            response = client.get(
                "/api/v1/audit/checkpoint/list",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 200


class TestIngestEndpoints:
    """Test data ingestion endpoints authorization."""
    
    def test_ingest_csv_admin_analyst(self, admin_token, analyst_token):
        """Admin and analyst can ingest CSV."""
        # Note: Actual file upload would require multipart/form-data
        # This tests authorization layer only
        for token in [admin_token, analyst_token]:
            response = client.post(
                "/api/v1/ingest/csv",
                headers={"Authorization": f"Bearer {token}"}
            )
            # May fail with 400/422 for missing file, but not 403
            assert response.status_code != 403
    
    def test_ingest_csv_viewer_forbidden(self, viewer_token):
        """Viewers cannot ingest CSV."""
        response = client.post(
            "/api/v1/ingest/csv",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403
    
    def test_rollback_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can rollback ingestion."""
        # Admin can
        response = client.delete(
            "/api/v1/ingest/history/1/rollback",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 404]
        
        # Analyst cannot
        response = client.delete(
            "/api/v1/ingest/history/1/rollback",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.delete(
            "/api/v1/ingest/history/1/rollback",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403


class TestUserManagement:
    """Test user management endpoints authorization."""
    
    def test_list_users_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can list users."""
        # Admin can
        response = client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        
        # Analyst cannot
        response = client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403
    
    def test_create_user_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can create users."""
        user_data = {
            "email": "newuser@test.com",
            "name": "New User",
            "password": "password123",
            "role": "analyst"
        }
        
        # Admin can
        response = client.post(
            "/api/v1/users",
            json=user_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 201, 409]  # 409 if exists
        
        # Analyst cannot
        response = client.post(
            "/api/v1/users",
            json=user_data,
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.post(
            "/api/v1/users",
            json=user_data,
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403


class TestQuarantineEndpoints:
    """Test quarantine endpoints authorization."""
    
    def test_list_quarantine_authenticated(self, admin_token, analyst_token, viewer_token):
        """All authenticated users can view quarantine."""
        for token in [admin_token, analyst_token, viewer_token]:
            response = client.get(
                "/api/v1/quarantine",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 200
    
    def test_release_quarantine_admin_analyst(self, admin_token, analyst_token):
        """Admin and analyst can release from quarantine."""
        for token in [admin_token, analyst_token]:
            response = client.post(
                "/api/v1/quarantine/1/release",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code in [200, 404]
    
    def test_release_quarantine_viewer_forbidden(self, viewer_token):
        """Viewers cannot release from quarantine."""
        response = client.post(
            "/api/v1/quarantine/1/release",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403
    
    def test_delete_quarantine_admin_only(self, admin_token, analyst_token, viewer_token):
        """Only admin can delete from quarantine."""
        # Admin can (but may be blocked by DEMO_MODE check)
        response = client.delete(
            "/api/v1/quarantine/1",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code in [200, 204, 403, 404]
        
        # Analyst cannot
        response = client.delete(
            "/api/v1/quarantine/1",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        assert response.status_code == 403
        
        # Viewer cannot
        response = client.delete(
            "/api/v1/quarantine/1",
            headers={"Authorization": f"Bearer {viewer_token}"}
        )
        assert response.status_code == 403


class TestHorizontalPrivilegeEscalation:
    """Test for horizontal privilege escalation vulnerabilities."""
    
    def test_cannot_access_other_user_data(self, analyst_token, db: Session):
        """Users cannot access other users' private data."""
        # Create another user
        other_user = User(
            email="other@test.com",
            name="Other User",
            hashed_password="fake_hash",
            role="analyst"
        )
        db.add(other_user)
        db.commit()
        
        # Try to access other user's profile (if endpoint exists)
        response = client.get(
            f"/api/v1/users/{other_user.id}",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        # Should either be 403 or only return public data
        if response.status_code == 200:
            data = response.json()
            # Should not include sensitive data like hashed_password
            assert "hashed_password" not in data
            assert "password" not in data


class TestTokenValidation:
    """Test token validation and expiration."""
    
    def test_invalid_token(self):
        """Invalid tokens are rejected."""
        response = client.get(
            "/api/v1/tenders",
            headers={"Authorization": "Bearer invalid_token_12345"}
        )
        assert response.status_code == 401
    
    def test_malformed_token(self):
        """Malformed tokens are rejected."""
        response = client.get(
            "/api/v1/tenders",
            headers={"Authorization": "Bearer"}
        )
        assert response.status_code == 401
    
    def test_missing_bearer_prefix(self):
        """Tokens without Bearer prefix are rejected."""
        response = client.get(
            "/api/v1/tenders",
            headers={"Authorization": "sometoken"}
        )
        assert response.status_code == 401


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
