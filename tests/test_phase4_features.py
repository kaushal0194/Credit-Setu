"""
CreditSetu – Phase 4 Feature Engineering Pipeline Test Suite (Expanded)
========================================================================
Comprehensive unit and integration tests for Phase 4 feature extraction,
data quality metadata, leakage prevention, user isolation, formula accuracy,
and zero-division safety.

Required Test Coverage:
  1. Empty transaction history handled safely
  2. Single transaction history handled safely
  3. Credit-only history handled safely
  4. Debit-only history handled safely
  5. Mixed credit/debit transaction history works
  6. Zero-income case handled without division-by-zero
  7. Missing balances (all null) handled safely
  8. Partial missing balances handled safely
  9. Cutoff date excludes future transactions
 10. Transactions outside 90-day window handled correctly
 11. Deterministic and reproducible output
 12. Feature version ("1.0") present
 13. Authenticated endpoint returns HTTP 200
 14. Unauthenticated endpoint returns HTTP 401
 15. User isolation (no cross-user leakage)
 16. Absence of credit score / ML fields
 17. Transaction database immutability
 18. All four behavioral feature groups present
 19. Zero-division cases handled safely (returns None/0.0)
 20. Growth calculations (inflow growth, tx count growth, net flow trend)
 21. Income coefficient of variation calculation across periods
 22. High-expense period ratio calculation (threshold: 1.5 * avg_monthly_expense)
"""

import os
import io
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
from models.transaction import Transaction
from services.feature_engineering import FEATURE_VERSION

# SQLite in-memory DB with StaticPool for test isolation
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
    client.post("/api/v1/auth/register", json={
        "email": "feat_a@creditsetu.org",
        "full_name": "Feature User Alpha",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_a = client.post("/api/v1/auth/login", json={
        "email": "feat_a@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    client.post("/api/v1/auth/register", json={
        "email": "feat_b@creditsetu.org",
        "full_name": "Feature User Beta",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_b = client.post("/api/v1/auth/login", json={
        "email": "feat_b@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    return {
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "headers_b": {"Authorization": f"Bearer {token_b}"},
    }


class TestFeatureEngineeringEdgeCases:
    """Unit tests for transaction history edge cases and safe fallbacks."""

    def test_empty_transaction_history_handled_safely(self, client, auth_tokens):
        response = client.get("/api/v1/features", headers=auth_tokens["headers_a"])
        assert response.status_code == 200
        data = response.json()
        assert data["feature_version"] == "1.0"
        assert data["data_quality"]["transaction_count"] == 0
        assert data["data_quality"]["sufficient_history"] is False
        assert data["income_stability"]["total_income"] == 0.0
        assert data["income_stability"]["average_monthly_income"] == 0.0
        assert data["income_stability"]["average_income_per_transaction"] is None
        assert data["expense_risk"]["average_monthly_expense"] == 0.0
        assert data["expense_risk"]["expense_to_income_ratio"] is None
        assert data["repayment_capacity"]["average_balance"] is None
        assert data["business_growth"]["net_cash_flow_trend"] == "NEUTRAL"

    def test_single_transaction_history_handled_safely(self, client, auth_tokens):
        csv_content = "transaction_id,transaction_date,transaction_type,amount,balance_after_transaction\nTXN_SINGLE,2026-09-01,CREDIT,1200.00,1200.00\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("single.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        assert data["data_quality"]["transaction_count"] == 1
        assert data["data_quality"]["sufficient_history"] is False
        assert data["income_stability"]["total_income"] == 1200.0
        assert data["income_stability"]["average_monthly_income"] == 400.0  # 1200 / 3
        assert data["expense_risk"]["total_expense"] == 0.0

    def test_credit_only_history_handled_safely(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "TXN_C1,2026-09-01,CREDIT,3000.00\n"
            "TXN_C2,2026-09-05,CREDIT,3000.00\n"
            "TXN_C3,2026-09-10,CREDIT,3000.00\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("cr.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        assert data["income_stability"]["total_income"] == 9000.0
        assert data["income_stability"]["average_monthly_income"] == 3000.0  # 9000 / 3
        assert data["expense_risk"]["total_expense"] == 0.0
        assert data["expense_risk"]["average_monthly_expense"] == 0.0
        assert data["expense_risk"]["expense_to_income_ratio"] == 0.0
        assert data["expense_risk"]["net_cash_flow"] == 9000.0

    def test_debit_only_zero_income_no_division_by_zero(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "TXN_D1,2026-09-01,DEBIT,600.00\n"
            "TXN_D2,2026-09-02,DEBIT,300.00\n"
            "TXN_D3,2026-09-03,DEBIT,300.00\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("dr.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        assert data["income_stability"]["total_income"] == 0.0
        assert data["income_stability"]["average_monthly_income"] == 0.0
        assert data["expense_risk"]["total_expense"] == 1200.0
        assert data["expense_risk"]["average_monthly_expense"] == 400.0  # 1200 / 3
        assert data["expense_risk"]["expense_to_income_ratio"] is None  # Div-by-zero protected
        assert data["expense_risk"]["net_cash_flow"] == -1200.0

    def test_missing_balances_handled_safely(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description\n"
            "TXN_NO_BAL1,2026-09-01,CREDIT,1000.00,No Balance 1\n"
            "TXN_NO_BAL2,2026-09-02,DEBIT,200.00,No Balance 2\n"
            "TXN_NO_BAL3,2026-09-03,CREDIT,500.00,No Balance 3\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("nobal.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        assert data["data_quality"]["missing_balance_count"] == 3
        assert data["repayment_capacity"]["average_balance"] is None
        assert data["repayment_capacity"]["minimum_balance"] is None
        assert data["repayment_capacity"]["ending_balance"] is None
        assert data["repayment_capacity"]["cash_buffer_ratio"] is None

    def test_partial_missing_balances_handled_safely(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,balance_after_transaction\n"
            "TXN_P1,2026-09-01,CREDIT,1000.00,1000.00\n"
            "TXN_P2,2026-09-02,DEBIT,200.00,\n"  # missing balance
            "TXN_P3,2026-09-03,CREDIT,500.00,1300.00\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("pbal.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        assert data["data_quality"]["missing_balance_count"] == 1
        assert data["repayment_capacity"]["average_balance"] == 1150.00  # (1000 + 1300) / 2
        assert data["repayment_capacity"]["minimum_balance"] == 1000.00
        assert data["repayment_capacity"]["ending_balance"] == 1300.00

    def test_cutoff_as_of_date_prevents_future_leakage(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "TXN_PAST,2026-09-01 10:00:00,CREDIT,1000.00\n"
            "TXN_PAST2,2026-09-05 10:00:00,CREDIT,1000.00\n"
            "TXN_PAST3,2026-09-08 10:00:00,DEBIT,500.00\n"
            "TXN_FUTURE,2026-09-20 10:00:00,CREDIT,9000.00\n"  # Future transaction
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("leak.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        # Query features with cutoff as_of_date = 2026-09-10
        response = client.get("/api/v1/features?as_of_date=2026-09-10", headers=auth_tokens["headers_a"])
        assert response.status_code == 200
        data = response.json()
        assert data["data_quality"]["transaction_count"] == 3
        assert data["income_stability"]["total_income"] == 2000.0  # TXN_FUTURE strictly excluded


class TestFormulasAndGroupCalculations:
    """Detailed formula verification for all four behavioral feature groups."""

    def test_coefficient_of_variation_and_period_aggregates(self, client, auth_tokens):
        """
        Verify active/zero inflow months and income CV across 30-day periods:
        Period 1 (Days 1-30): CREDIT 3000.00
        Period 2 (Days 31-60): CREDIT 0.00
        Period 3 (Days 61-90): CREDIT 6000.00
        Total Income = 9000.00
        Period Inflows = [3000, 0, 6000]
        Mean = 3000.0
        Var = ((3000-3000)^2 + (0-3000)^2 + (6000-3000)^2) / 3 = (0 + 9M + 9M) / 3 = 6,000,000
        StdDev = sqrt(6,000,000) = 2449.48974
        CV = 2449.48974 / 3000.0 = 0.8165
        """
        cutoff = "2026-09-30T00:00:00Z"
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "TXN_P1,2026-07-10 10:00:00,CREDIT,3000.00\n"
            "TXN_P1_D,2026-07-15 10:00:00,DEBIT,500.00\n"
            "TXN_P2_D,2026-08-15 10:00:00,DEBIT,500.00\n"
            "TXN_P3,2026-09-10 10:00:00,CREDIT,6000.00\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("cv.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get(f"/api/v1/features?as_of_date={cutoff}", headers=auth_tokens["headers_a"]).json()

        assert data["income_stability"]["total_income"] == 9000.00
        assert data["income_stability"]["average_monthly_income"] == 3000.00
        assert data["income_stability"]["active_inflow_months"] == 2
        assert data["income_stability"]["zero_inflow_months"] == 1
        assert data["income_stability"]["income_coefficient_of_variation"] == 0.8165

    def test_high_expense_period_ratio_and_buffer(self, client, auth_tokens):
        """
        Verify high expense period ratio:
        Cutoff: 2026-09-30
        Period 1 (July): DEBIT 200.00
        Period 2 (Aug): DEBIT 200.00
        Period 3 (Sept): DEBIT 2600.00
        Total Expense = 3000.00
        Average Monthly Expense = 1000.00
        Threshold = 1.5 * 1000 = 1500.00
        Periods exceeding 1500 = Period 3 only (2600 > 1500) -> 1 period out of 3 -> ratio = 0.3333
        """
        cutoff = "2026-09-30T00:00:00Z"
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,balance_after_transaction\n"
            "T_INC,2026-07-05 10:00:00,CREDIT,6000.00,6000.00\n"
            "T_E1,2026-07-10 10:00:00,DEBIT,200.00,5800.00\n"
            "T_E2,2026-08-10 10:00:00,DEBIT,200.00,5600.00\n"
            "T_E3,2026-09-10 10:00:00,DEBIT,2600.00,3000.00\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("exp.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get(f"/api/v1/features?as_of_date={cutoff}", headers=auth_tokens["headers_a"]).json()

        assert data["expense_risk"]["total_expense"] == 3000.00
        assert data["expense_risk"]["average_monthly_expense"] == 1000.00
        assert data["expense_risk"]["high_expense_period_ratio"] == 0.3333

        # Avg balance = (6000 + 5800 + 5600 + 3000) / 4 = 5100.00
        # Cash Buffer Ratio = 5100.00 / 1000.00 (avg monthly expense) = 5.1
        assert data["repayment_capacity"]["average_balance"] == 5100.00
        assert data["repayment_capacity"]["cash_buffer_ratio"] == 5.1

    def test_business_growth_proxies_positive_trend(self, client, auth_tokens):
        """
        P1 (July): Credit 1000.00, 1 Tx, Net +1000
        P2 (Aug): Credit 2000.00, 2 Tx, Net +2000
        P3 (Sept): Credit 3000.00, 3 Tx, Net +3000
        Inflow growth = (3000 - 1000) / 1000 = 2.0 (200% growth)
        Tx count growth = (3 - 1) / 1 = 2.0
        Net flow trend = POSITIVE
        """
        cutoff = "2026-09-30T00:00:00Z"
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount\n"
            "G_1,2026-07-10 10:00:00,CREDIT,1000.00\n"
            "G_2,2026-08-10 10:00:00,CREDIT,1000.00\n"
            "G_3,2026-08-20 10:00:00,CREDIT,1000.00\n"
            "G_4,2026-09-05 10:00:00,CREDIT,1000.00\n"
            "G_5,2026-09-15 10:00:00,CREDIT,1000.00\n"
            "G_6,2026-09-25 10:00:00,CREDIT,1000.00\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("growth.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get(f"/api/v1/features?as_of_date={cutoff}", headers=auth_tokens["headers_a"]).json()

        assert data["business_growth"]["inflow_growth_trend_proxy"] == 2.0
        assert data["business_growth"]["transaction_volume_trend_proxy"] == 2.0
        assert data["business_growth"]["net_cash_flow_trend"] == "POSITIVE"

    def test_reproducibility_same_input_produces_same_output(self, client, auth_tokens):
        csv_content = "transaction_id,transaction_date,transaction_type,amount\nTXN_R1,2026-09-01,CREDIT,1500.00\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("r.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        as_of = "2026-09-28T00:00:00Z"
        run1 = client.get(f"/api/v1/features?as_of_date={as_of}", headers=auth_tokens["headers_a"]).json()
        run2 = client.get(f"/api/v1/features?as_of_date={as_of}", headers=auth_tokens["headers_a"]).json()
        assert run1 == run2


class TestUserIsolationAndScopeGovernance:
    """Test suite for user ownership isolation, security, and governance compliance."""

    def test_authenticated_endpoint_returns_200(self, client, auth_tokens):
        response = client.get("/api/v1/features", headers=auth_tokens["headers_a"])
        assert response.status_code == 200

    def test_unauthenticated_endpoint_returns_401(self, client):
        response = client.get("/api/v1/features")
        assert response.status_code == 401

    def test_user_can_access_only_their_own_features(self, client, auth_tokens):
        # User A uploads data
        csv_a = "transaction_id,transaction_date,transaction_type,amount\nTXN_USER_A_FEAT,2026-09-01,CREDIT,8000.00\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        # User B fetches features
        data_b = client.get("/api/v1/features", headers=auth_tokens["headers_b"]).json()
        assert data_b["income_stability"]["total_income"] == 0.0  # Does not leak User A's 8000.00

    def test_no_credit_score_or_ml_fields_in_output(self, client, auth_tokens):
        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        raw_text = str(data).lower()
        assert "credit_score" not in raw_text
        assert "score" not in data
        assert "risk_score" not in raw_text
        assert "shap" not in raw_text
        assert "prediction" not in raw_text

    def test_presence_of_all_four_behavioral_feature_groups(self, client, auth_tokens):
        data = client.get("/api/v1/features", headers=auth_tokens["headers_a"]).json()
        assert "income_stability" in data
        assert "expense_risk" in data
        assert "repayment_capacity" in data
        assert "business_growth" in data

    def test_phase3_transaction_db_data_remains_unchanged(self, client, auth_tokens, test_db):
        csv_content = "transaction_id,transaction_date,transaction_type,amount\nTXN_READONLY,2026-09-01,CREDIT,3000.00\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("ro.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        client.get("/api/v1/features", headers=auth_tokens["headers_a"])

        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "TXN_READONLY").first()
        assert tx is not None
        assert float(tx.amount) == 3000.00
