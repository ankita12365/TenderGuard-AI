"""
Authentication, DB-backed User, Rate Limiting, and Protected Endpoint Tests.
"""
from fastapi.testclient import TestClient


def test_login_success_unified_user(client: TestClient):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "demo123"},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "user@tenderguard.gov"
    assert data["user"]["role"] == "admin"


def test_login_wrong_password(client: TestClient):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "wrong_password"},
    )
    assert response.status_code == 401
    assert "detail" in response.json()


def test_login_nonexistent_user(client: TestClient):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@example.com", "password": "any_password"},
    )
    assert response.status_code == 401


def test_login_rate_limit(client: TestClient):
    for _ in range(10):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "user@tenderguard.gov", "password": "wrong_password"},
        )
        assert resp.status_code == 401

    resp11 = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "wrong_password"},
    )
    assert resp11.status_code == 429
    assert "too many" in resp11.json()["detail"].lower()


def test_protected_endpoints_require_auth(client: TestClient):
    protected_gets = [
        "/api/v1/tenders",
        "/api/v1/vendors",
        "/api/v1/review/queue",
        "/api/v1/quarantine",
        "/api/v1/audit/ledger",
        "/api/v1/ingest/history",
        "/api/v1/analytics/summary",
        "/api/v1/collusion/graph",
    ]
    for url in protected_gets:
        r = client.get(url)
        assert r.status_code == 401, f"Expected 401 on {url}, got {r.status_code}"

    r_score = client.post("/api/v1/score/999")
    assert r_score.status_code == 401


def test_authenticated_me_and_protected_access(client: TestClient, auth_headers: dict[str, str]):
    me = client.get("/api/v1/auth/me", headers=auth_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "user@tenderguard.gov"

    tenders = client.get("/api/v1/tenders", headers=auth_headers)
    assert tenders.status_code == 200
    assert isinstance(tenders.json(), list)


def test_change_password_and_relogin(client: TestClient, auth_headers: dict[str, str]):
    res = client.post(
        "/api/v1/auth/change-password",
        headers=auth_headers,
        json={"current_password": "demo123", "new_password": "newSecurePassword1!"},
    )
    assert res.status_code == 200

    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "demo123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "newSecurePassword1!"},
    )
    assert new_login.status_code == 200


def test_cookie_session_lifecycle_and_revocation(client: TestClient):
    # Login sets HttpOnly tg_session cookie and creates a tracked session
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "demo123"},
    )
    assert login_res.status_code == 200
    data = login_res.json()
    assert data["session_id"]
    assert "tg_session" in client.cookies

    # Cookie-only request (no Authorization header) succeeds
    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "user@tenderguard.gov"

    # Active sessions list includes current session
    sess_res = client.get("/api/v1/auth/sessions")
    assert sess_res.status_code == 200
    sessions = sess_res.json()
    assert len(sessions) >= 1
    assert any(s["session_id"] == data["session_id"] and s["is_current"] for s in sessions)

    # Logout revokes session and clears cookie, so old bearer token is also rejected
    old_token = data["access_token"]
    logout_res = client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {old_token}"},
    ).status_code == 401


def test_logout_all_sessions(client: TestClient):
    r1 = client.post("/api/v1/auth/login", json={"email": "user@tenderguard.gov", "password": "demo123"})
    t1 = r1.json()["access_token"]
    r2 = client.post("/api/v1/auth/login", json={"email": "user@tenderguard.gov", "password": "demo123"})
    t2 = r2.json()["access_token"]

    sessions_res = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {t2}"})
    assert sessions_res.status_code == 200
    assert len(sessions_res.json()) >= 2

    out_res = client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {t2}"})
    assert out_res.status_code == 200
    assert out_res.json()["revoked_count"] >= 2

    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t1}"}).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 401


def test_password_change_revokes_other_sessions_and_production_rejects_weak_defaults(
    client: TestClient,
    db_session,
    monkeypatch,
):
    from app.api.endpoints.auth import ensure_default_user
    from app.core.config import settings
    from app.core.security import create_access_token
    from app.models.user import User

    # Login twice to create two separate active sessions
    s1 = client.post("/api/v1/auth/login", json={"email": "user@tenderguard.gov", "password": "demo123"}).json()
    s2 = client.post("/api/v1/auth/login", json={"email": "user@tenderguard.gov", "password": "demo123"}).json()
    t1, t2 = s1["access_token"], s2["access_token"]

    # Change password using session 2 -> session 1 must be revoked
    cp = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {t2}"},
        json={"current_password": "demo123", "new_password": "StrongNewPassword123!"},
    )
    assert cp.status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t1}"}).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 200

    # Non-admin auditor role gets 403 on admin-only endpoints
    auditor_tok = create_access_token({"sub": "auditor@tenderguard.gov", "name": "Auditor", "role": "auditor"})
    assert client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {auditor_tok}"}).status_code == 403
    assert client.post("/api/v1/score/batch", headers={"Authorization": f"Bearer {auditor_tok}"}).status_code == 403

    # Production environment rejects weak default password when seeding empty DB
    db_session.query(User).delete()
    db_session.flush()
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "DEFAULT_USER_EMAIL", "admin@prod.gov")
    monkeypatch.setattr(settings, "DEFAULT_USER_PASSWORD", "demo123")
    import pytest
    with pytest.raises(RuntimeError, match="weak or default password"):
        ensure_default_user(db_session)


def test_malformed_inputs_rejected(client: TestClient, auth_headers: dict[str, str]):
    # Malformed JSON on login -> 422
    r_bad_json = client.post(
        "/api/v1/auth/login",
        content="{not-valid-json",
        headers={"Content-Type": "application/json"},
    )
    assert r_bad_json.status_code == 422

    # Invalid column_mapping JSON on ingest -> 400
    r_bad_map = client.post(
        "/api/v1/ingest/csv?sheet=tenders",
        headers=auth_headers,
        data={"column_mapping": "{bad-json"},
        files={"file": ("t.csv", b"title,department\nTest,Dept\n", "text/csv")},
    )
    assert r_bad_map.status_code in (400, 422)
