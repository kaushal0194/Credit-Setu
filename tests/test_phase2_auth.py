"""
CreditSetu – Phase 2 Authentication & User System Test Suite
============================================================
Comprehensive unit and integration tests for Phase 2 authentication and user management.

Test Cases Covered:
  1. Successful registration
  2. Duplicate registration
  3. Invalid registration data
  4. Successful login
  5. Incorrect password
  6. Unknown user
  7. Authentication-protected endpoint (/api/v1/auth/me)
  8. Invalid/expired authentication token
  9. User ID uniqueness
 10. Role handling (END_USER vs LENDER)
 11. Password storage is not plaintext
 12. Strict Security: Missing JWT_SECRET_KEY raises RuntimeError
"""

import os
import importlib
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure JWT_SECRET_KEY is present for test environment
os.environ["JWT_SECRET_KEY"] = os.getenv(
    "JWT_SECRET_KEY", "creditsetu_test_secret_key_2026_strict_security"
)

from db.database import Base, get_db
from main import app
from models.user import User

# Use in-memory SQLite database with StaticPool for test isolation
engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def test_db():
    """Creates a fresh in-memory database schema before each test function."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(test_db):
    """Provides FastAPI TestClient wired to the test database session."""
    def _override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class TestUserRegistration:
    """Test suite for POST /api/v1/auth/register."""

    def test_successful_registration(self, client):
        payload = {
            "email": "vendor@creditsetu.org",
            "full_name": "Ramesh Kumar",
            "password": "SecurePassword123!",
            "role": "END_USER",
        }
        response = client.post("/api/v1/auth/register", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "vendor@creditsetu.org"
        assert data["full_name"] == "Ramesh Kumar"
        assert data["role"] == "END_USER"
        assert data["user_id"].startswith("USR_")
        assert "password" not in data
        assert "hashed_password" not in data

    def test_duplicate_registration_fails(self, client):
        payload = {
            "email": "shopkeeper@creditsetu.org",
            "full_name": "Priya Sharma",
            "password": "Password123!",
            "role": "END_USER",
        }
        r1 = client.post("/api/v1/auth/register", json=payload)
        assert r1.status_code == 201

        # Attempt duplicate registration with same email
        r2 = client.post("/api/v1/auth/register", json=payload)
        assert r2.status_code == 400
        assert "already registered" in r2.json()["detail"].lower()

    def test_invalid_registration_data(self, client):
        # Invalid email format
        r1 = client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
            "full_name": "Invalid User",
            "password": "Password123!",
            "role": "END_USER",
        })
        assert r1.status_code == 422

        # Password too short (< 6 chars)
        r2 = client.post("/api/v1/auth/register", json={
            "email": "valid@creditsetu.org",
            "full_name": "Valid Name",
            "password": "123",
            "role": "END_USER",
        })
        assert r2.status_code == 422


class TestUserLogin:
    """Test suite for POST /api/v1/auth/login."""

    def test_successful_login(self, client):
        # Register user first
        reg_payload = {
            "email": "gigworker@creditsetu.org",
            "full_name": "Sunil Verma",
            "password": "MySecretPassword123",
            "role": "END_USER",
        }
        client.post("/api/v1/auth/register", json=reg_payload)

        # Login
        login_payload = {
            "email": "gigworker@creditsetu.org",
            "password": "MySecretPassword123",
        }
        response = client.post("/api/v1/auth/login", json=login_payload)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == "gigworker@creditsetu.org"

    def test_incorrect_password_fails(self, client):
        reg_payload = {
            "email": "user_wrongpw@creditsetu.org",
            "full_name": "Anil User",
            "password": "CorrectPassword123",
            "role": "END_USER",
        }
        client.post("/api/v1/auth/register", json=reg_payload)

        login_payload = {
            "email": "user_wrongpw@creditsetu.org",
            "password": "WrongPassword123",
        }
        response = client.post("/api/v1/auth/login", json=login_payload)
        assert response.status_code == 401
        assert "incorrect" in response.json()["detail"].lower()

    def test_unknown_user_login_fails(self, client):
        login_payload = {
            "email": "ghost@creditsetu.org",
            "password": "SomePassword123",
        }
        response = client.post("/api/v1/auth/login", json=login_payload)
        assert response.status_code == 401


class TestProtectedEndpoints:
    """Test suite for GET /api/v1/auth/me and Bearer auth protection."""

    def test_authentication_protected_endpoint(self, client):
        # Register & Login
        reg_payload = {
            "email": "protected@creditsetu.org",
            "full_name": "Protected User",
            "password": "SecurePassword123",
            "role": "END_USER",
        }
        client.post("/api/v1/auth/register", json=reg_payload)
        login_res = client.post("/api/v1/auth/login", json={
            "email": "protected@creditsetu.org",
            "password": "SecurePassword123",
        }).json()

        token = login_res["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Request /me with valid token
        response = client.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "protected@creditsetu.org"
        assert data["full_name"] == "Protected User"

    def test_invalid_or_missing_auth_token_fails(self, client):
        # Missing token
        r1 = client.get("/api/v1/auth/me")
        assert r1.status_code == 401

        # Invalid token string
        r2 = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid_token_123"})
        assert r2.status_code == 401


class TestUserIdentityAndSecurity:
    """Test suite for User ID uniqueness, role handling, password security, and secret key enforcement."""

    def test_user_id_uniqueness(self, client):
        u1 = client.post("/api/v1/auth/register", json={
            "email": "user1@creditsetu.org",
            "full_name": "User One",
            "password": "Password123!",
            "role": "END_USER",
        }).json()

        u2 = client.post("/api/v1/auth/register", json={
            "email": "user2@creditsetu.org",
            "full_name": "User Two",
            "password": "Password123!",
            "role": "END_USER",
        }).json()

        assert u1["user_id"] != u2["user_id"]
        assert u1["user_id"].startswith("USR_")
        assert u2["user_id"].startswith("USR_")

    def test_role_handling(self, client, test_db):
        # 1. Normal registration creates END_USER
        end_user_res = client.post("/api/v1/auth/register", json={
            "email": "vendor_role@creditsetu.org",
            "full_name": "Vendor Role User",
            "password": "Password123!",
            "role": "END_USER",
        })
        assert end_user_res.status_code == 201
        assert end_user_res.json()["role"] == "END_USER"

        # 2. Sending role=LENDER via public registration MUST be rejected
        lender_attempt = client.post("/api/v1/auth/register", json={
            "email": "lender_role@creditsetu.org",
            "full_name": "Lender Officer",
            "password": "Password123!",
            "role": "LENDER",
        })
        assert lender_attempt.status_code == 422

        # 3. Sending unauthorized role values MUST be rejected
        admin_attempt = client.post("/api/v1/auth/register", json={
            "email": "admin_role@creditsetu.org",
            "full_name": "Admin Attacker",
            "password": "Password123!",
            "role": "ADMIN",
        })
        assert admin_attempt.status_code == 422

        # 4. Admin-provisioned LENDER can still authenticate and receive LENDER JWT
        from repositories.sqlite_repo import SQLiteRepository
        from scripts.create_lender import create_lender_account

        create_lender_account(
            repo=SQLiteRepository(test_db),
            email="lender_provisioned@creditsetu.org",
            full_name="Provisioned Lender",
            password="LenderPassword123!",
        )
        login_res = client.post("/api/v1/auth/login", json={
            "email": "lender_provisioned@creditsetu.org",
            "password": "LenderPassword123!",
        })
        assert login_res.status_code == 200
        assert login_res.json()["user"]["role"] == "LENDER"

    def test_password_storage_is_not_plaintext(self, client, test_db):
        raw_password = "SuperSecretPlaintextPassword123!"
        client.post("/api/v1/auth/register", json={
            "email": "secure_storage@creditsetu.org",
            "full_name": "Secure Storage Test",
            "password": raw_password,
            "role": "END_USER",
        })

        # Query database directly
        db_user = test_db.query(User).filter(User.email == "secure_storage@creditsetu.org").first()
        assert db_user is not None
        assert db_user.hashed_password != raw_password
        assert db_user.hashed_password.startswith("$2b$") or len(db_user.hashed_password) >= 50

    def test_missing_jwt_secret_key_raises_runtime_error(self, monkeypatch):
        import core.security as sec_module

        monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: None)
        monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
        with pytest.raises(RuntimeError, match="FATAL SECURITY CONFIGURATION ERROR"):
            importlib.reload(sec_module)

        # Restore env key and reload module cleanly
        monkeypatch.setenv("JWT_SECRET_KEY", "creditsetu_test_secret_key_2026_strict_security")
        importlib.reload(sec_module)
