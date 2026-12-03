"""
CreditSetu – Phase 3 Bank Transaction Ingestion & Data Pipeline Test Suite
===========================================================================
Comprehensive unit and integration tests for Phase 3 transaction ingestion,
validation, normalization, user ownership isolation, and Mock Account Aggregator.

Corrections Verified:
  - Global transaction_id uniqueness system-wide across all users
  - Fixed-precision Decimal/Numeric monetary storage and 2 decimal place handling
"""

import os
import io
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Set JWT secret key for test environment
os.environ["JWT_SECRET_KEY"] = os.getenv(
    "JWT_SECRET_KEY", "creditsetu_test_secret_key_2026_strict_security"
)

from db.database import Base, get_db
from main import app
from models.user import User
from models.transaction import Transaction
from services.transaction_ingestion import normalize_transaction_type, parse_transaction_date

# SQLite in-memory DB with StaticPool for test thread safety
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


@pytest.fixture(scope="function")
def auth_tokens(client):
    """Registers and logs in two users (User A & User B), returning auth headers."""
    # Register User A
    client.post("/api/v1/auth/register", json={
        "email": "user_a@creditsetu.org",
        "full_name": "User Alpha",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_a = client.post("/api/v1/auth/login", json={
        "email": "user_a@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    # Register User B
    client.post("/api/v1/auth/register", json={
        "email": "user_b@creditsetu.org",
        "full_name": "User Beta",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_b = client.post("/api/v1/auth/login", json={
        "email": "user_b@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    return {
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "headers_b": {"Authorization": f"Bearer {token_b}"},
    }


class TestCSVUploadIngestion:
    """Test suite for POST /api/v1/transactions/upload-csv."""

    def test_authenticated_csv_upload_succeeds(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description,balance_after_transaction\n"
            "TXN_001,2026-09-01 10:00:00,CREDIT,10000.00,Salary Payout,10000.00\n"
            "TXN_002,2026-09-02 11:30:00,DEBIT,1500.00,Inventory Purchase,8500.00\n"
        )
        files = {"file": ("transactions.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        response = client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])
        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "success"
        assert data["source"] == "CSV_UPLOAD"
        assert data["total_rows"] == 2
        assert data["accepted_rows"] == 2
        assert data["rejected_rows"] == 0
        assert "TXN_001" in data["accepted_transaction_ids"]

    def test_unauthenticated_csv_upload_fails(self, client):
        csv_content = "transaction_id,transaction_date,transaction_type,amount\nTXN_001,2026-09-01,CREDIT,100.00"
        files = {"file": ("transactions.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        response = client.post("/api/v1/transactions/upload-csv", files=files)
        assert response.status_code == 401

    def test_valid_csv_rows_stored_in_db(self, client, auth_tokens, test_db):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description,balance_after_transaction\n"
            "TXN_DB_1,2026-09-05,cr,5000.50,Deposit,5000.50\n"
        )
        files = {"file": ("data.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])

        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "TXN_DB_1").first()
        assert tx is not None
        assert tx.transaction_type == "CREDIT"
        assert Decimal(str(tx.amount)) == Decimal("5000.50")

    def test_invalid_file_extension_rejected(self, client, auth_tokens):
        files = {"file": ("data.txt", io.BytesIO(b"some text"), "text/plain")}
        response = client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])
        assert response.status_code == 400
        assert "Only .csv files are supported" in response.json()["detail"]

    def test_missing_required_columns_rejected(self, client, auth_tokens):
        csv_content = "transaction_id,transaction_date,transaction_type\nTXN_99,2026-09-01,CREDIT\n"
        files = {"file": ("bad_headers.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        response = client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])
        assert response.status_code == 400
        assert "missing required header columns" in response.json()["detail"].lower()

    def test_invalid_row_values_handled(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "TXN_VALID,2026-09-01,CREDIT,1000.00\n"
            "TXN_BAD_AMOUNT,2026-09-02,CREDIT,-500.00\n"
            "TXN_BAD_TYPE,2026-09-03,UNKNOWN_TYPE,300.00\n"
            "TXN_BAD_DATE,INVALID_DATE,CREDIT,200.00\n"
        )
        files = {"file": ("mixed.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        response = client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])
        assert response.status_code == 201
        data = response.json()
        assert data["total_rows"] == 4
        assert data["accepted_rows"] == 1
        assert data["rejected_rows"] == 3

    def test_duplicate_transaction_id_handling(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "TXN_DUP,2026-09-01,CREDIT,1000.00\n"
            "TXN_DUP,2026-09-01,CREDIT,1000.00\n"
        )
        files = {"file": ("dup.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        response = client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])
        assert response.status_code == 201
        data = response.json()
        assert data["accepted_rows"] == 1
        assert data["rejected_rows"] == 1

    def test_global_transaction_id_uniqueness_across_users(self, client, auth_tokens):
        # User A uploads TXN_SHARED_100
        csv_a = "transaction_id,transaction_date,transaction_type,amount\nTXN_SHARED_100,2026-09-01,CREDIT,1500.00\n"
        res_a = client.post("/api/v1/transactions/upload-csv", files={"file": ("a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])
        assert res_a.json()["accepted_rows"] == 1

        # User B attempts to upload same TXN_SHARED_100
        csv_b = "transaction_id,transaction_date,transaction_type,amount\nTXN_SHARED_100,2026-09-02,CREDIT,2500.00\n"
        res_b = client.post("/api/v1/transactions/upload-csv", files={"file": ("b.csv", io.BytesIO(csv_b.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_b"])
        assert res_b.status_code == 201
        data_b = res_b.json()
        assert data_b["accepted_rows"] == 0
        assert data_b["rejected_rows"] == 1
        assert data_b["rejection_details"][0]["reason"] == "Duplicate transaction_id"

    def test_decimal_monetary_precision_preservation(self, client, auth_tokens, test_db):
        csv_precision = (
            "transaction_id,transaction_date,transaction_type,amount,balance_after_transaction\n"
            "TXN_PRECISION_1,2026-09-10,CREDIT,123456.78,987654.32\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("p.csv", io.BytesIO(csv_precision.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "TXN_PRECISION_1").first()
        assert Decimal(str(tx.amount)) == Decimal("123456.78")
        assert Decimal(str(tx.balance_after_transaction)) == Decimal("987654.32")

    def test_empty_csv_handled_safely(self, client, auth_tokens):
        files = {"file": ("empty.csv", io.BytesIO(b""), "text/csv")}
        response = client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])
        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()


class TestUserIsolationAndSecurity:
    """Test suite for user transaction ownership and cross-user isolation."""

    def test_uploaded_transactions_belong_to_authenticated_user(self, client, auth_tokens, test_db):
        csv_content = "transaction_id,transaction_date,transaction_type,amount\nTXN_USER_A,2026-09-01,CREDIT,2000.00\n"
        files = {"file": ("data.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
        client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])

        user_a_profile = client.get("/api/v1/auth/me", headers=auth_tokens["headers_a"]).json()
        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "TXN_USER_A").first()
        assert tx.user_id == user_a_profile["user_id"]

    def test_user_a_cannot_retrieve_user_b_transactions(self, client, auth_tokens):
        csv_a = "transaction_id,transaction_date,transaction_type,amount\nTXN_SECRET_A,2026-09-01,CREDIT,5000.00\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        csv_b = "transaction_id,transaction_date,transaction_type,amount\nTXN_SECRET_B,2026-09-01,CREDIT,9000.00\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("b.csv", io.BytesIO(csv_b.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_b"])

        res_a = client.get("/api/v1/transactions", headers=auth_tokens["headers_a"]).json()
        ids_a = [t["transaction_id"] for t in res_a]
        assert "TXN_SECRET_A" in ids_a
        assert "TXN_SECRET_B" not in ids_a

        res_b = client.get("/api/v1/transactions", headers=auth_tokens["headers_b"]).json()
        ids_b = [t["transaction_id"] for t in res_b]
        assert "TXN_SECRET_B" in ids_b
        assert "TXN_SECRET_A" not in ids_b

    def test_user_id_column_in_csv_cannot_override_jwt_identity(self, client, auth_tokens, test_db):
        csv_hack = (
            "user_id,transaction_id,transaction_date,transaction_type,amount\n"
            "USR_HACKER,TXN_SPOOF_1,2026-09-01,CREDIT,1000.00\n"
        )
        files = {"file": ("hack.csv", io.BytesIO(csv_hack.encode("utf-8")), "text/csv")}
        client.post("/api/v1/transactions/upload-csv", files=files, headers=auth_tokens["headers_a"])

        user_a_id = client.get("/api/v1/auth/me", headers=auth_tokens["headers_a"]).json()["user_id"]
        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "TXN_SPOOF_1").first()
        assert tx.user_id == user_a_id
        assert tx.user_id != "USR_HACKER"


class TestMockAccountAggregator:
    """Test suite for POST /api/v1/transactions/mock-account-aggregator."""

    def test_mock_aa_ingestion_succeeds(self, client, auth_tokens):
        payload = {
            "consent_handle": "CONSENT_TEST_888",
            "aa_provider": "MOCK_AA_PROVIDER",
            "transactions": [
                {
                    "transaction_id": "TXN_AA_1",
                    "transaction_date": "2026-09-10T08:30:00",
                    "transaction_type": "income",
                    "amount": 7500.25,
                    "description": "UPI Customer Deposit",
                    "balance_after_transaction": 7500.25,
                },
                {
                    "transaction_id": "TXN_AA_2",
                    "transaction_date": "2026-09-11T12:00:00",
                    "transaction_type": "withdrawal",
                    "amount": 1200.50,
                    "description": "ATM Cash Withdrawal",
                    "balance_after_transaction": 6299.75,
                },
            ],
        }
        response = client.post("/api/v1/transactions/mock-account-aggregator", json=payload, headers=auth_tokens["headers_a"])
        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "success"
        assert data["source"] == "MOCK_ACCOUNT_AGGREGATOR"
        assert data["accepted_rows"] == 2
        assert "TXN_AA_1" in data["accepted_transaction_ids"]

    def test_mock_aa_and_csv_use_same_normalization(self, client, auth_tokens, test_db):
        payload = {
            "transactions": [
                {
                    "transaction_id": "TXN_AA_NORM",
                    "transaction_date": "2026-09-12",
                    "transaction_type": "cr",
                    "amount": 3000.00,
                }
            ]
        }
        client.post("/api/v1/transactions/mock-account-aggregator", json=payload, headers=auth_tokens["headers_a"])
        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "TXN_AA_NORM").first()
        assert tx.transaction_type == "CREDIT"

    def test_mock_aa_rejects_invalid_data(self, client, auth_tokens):
        payload = {
            "transactions": [
                {
                    "transaction_id": "TXN_INVALID_AA",
                    "transaction_date": "2026-09-12",
                    "transaction_type": "CREDIT",
                    "amount": -100.00,
                }
            ]
        }
        response = client.post("/api/v1/transactions/mock-account-aggregator", json=payload, headers=auth_tokens["headers_a"])
        assert response.status_code == 422


class TestNormalizerFunctions:
    """Direct unit tests for normalizer utilities."""

    def test_normalize_transaction_type_aliases(self):
        assert normalize_transaction_type("credit") == "CREDIT"
        assert normalize_transaction_type("CR") == "CREDIT"
        assert normalize_transaction_type("income") == "CREDIT"
        assert normalize_transaction_type("debit") == "DEBIT"
        assert normalize_transaction_type("DR") == "DEBIT"
        assert normalize_transaction_type("expense") == "DEBIT"
        assert normalize_transaction_type("INVALID") is None

    def test_parse_transaction_date_formats(self):
        d1 = parse_transaction_date("2026-09-28")
        assert d1.year == 2026 and d1.month == 9 and d1.day == 28

        d2 = parse_transaction_date("28-09-2026")
        assert d2.year == 2026 and d2.month == 9 and d2.day == 28

        assert parse_transaction_date("invalid_date_str") is None
