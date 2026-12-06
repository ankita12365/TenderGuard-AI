"""
Pytest fixtures for TenderGuard AI test suite.
"""
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import _LOGIN_ATTEMPTS
from app.main import AUTH_RATE_LIMIT_STORE, RATE_LIMIT_STORE, app as fastapi_app
import app.models  # noqa: F401
from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.bid import Bid

# Default to isolated in-memory SQLite unless TEST_DATABASE_URL is explicitly set
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")

if TEST_DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
else:
    engine = create_engine(TEST_DATABASE_URL)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session() -> Session:
    _LOGIN_ATTEMPTS.clear()
    AUTH_RATE_LIMIT_STORE.clear()
    RATE_LIMIT_STORE.clear()
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    from app.models.user import User
    from app.core.security import hash_password
    if session.query(User).count() == 0:
        session.add(User(
            email="user@tenderguard.gov",
            name="TenderGuard Test User",
            role="admin",
            password_hash=hash_password("demo123"),
            is_active=True,
        ))
        session.flush()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def client(db_session: Session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "user@tenderguard.gov", "password": "demo123"},
    )
    assert resp.status_code == 200, f"Login failed in fixture: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_vendor(db_session: Session) -> Vendor:
    vendor = Vendor(
        name="Test Vendor Ltd",
        registration_number="TEST-REG-001",
        address="123 Test Street",
        source="user_upload",
    )
    db_session.add(vendor)
    db_session.commit()
    db_session.refresh(vendor)
    return vendor


@pytest.fixture
def sample_tender(db_session: Session) -> Tender:
    tender = Tender(
        title="Test Procurement Project",
        department="Ministry of Testing",
        estimated_value=1000000,
        currency="USD",
        category="construction",
        description="A test tender for automated testing purposes.",
        status="open",
        source="user_upload",
    )
    db_session.add(tender)
    db_session.commit()
    db_session.refresh(tender)
    return tender


@pytest.fixture
def sample_bid(db_session: Session, sample_tender: Tender, sample_vendor: Vendor) -> Bid:
    bid = Bid(
        tender_id=sample_tender.id,
        vendor_id=sample_vendor.id,
        bid_amount=950000,
        is_winner=False,
        source="user_upload",
    )
    db_session.add(bid)
    db_session.commit()
    db_session.refresh(bid)
    return bid
