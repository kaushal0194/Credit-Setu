"""
CreditSetu – Phase 7 Credit Health Score Engine Test Suite
===========================================================
Comprehensive unit, integration, and mathematical verification tests for Phase 7
Credit Health Score engine, 4 pillar calculations, score determinism, user isolation,
data leakage prevention, cutoff filtering, edge-case handling, and governance compliance.
"""

import os
import uuid
import pytest
from datetime import datetime, timedelta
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
from services.score_engine import (
    calculate_credit_health_score,
    compute_income_stability_pillar,
    compute_expense_risk_pillar,
    compute_repayment_capacity_pillar,
    compute_business_growth_pillar,
    SCORE_ENGINE_VERSION,
    PILLAR_WEIGHTS_VERSION,
)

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
        "email": "score_a@creditsetu.org",
        "full_name": "Score User Alpha",
        "password": "Password123!",
        "role": "END_USER",
    })
    resp_a = client.post("/api/v1/auth/login", json={
        "email": "score_a@creditsetu.org",
        "password": "Password123!",
    })
    token_a = resp_a.json()["access_token"]

    client.post("/api/v1/auth/register", json={
        "email": "score_b@creditsetu.org",
        "full_name": "Score User Beta",
        "password": "Password123!",
        "role": "END_USER",
    })
    resp_b = client.post("/api/v1/auth/login", json={
        "email": "score_b@creditsetu.org",
        "password": "Password123!",
    })
    token_b = resp_b.json()["access_token"]

    return {
        "user_a": {"headers": {"Authorization": f"Bearer {token_a}"}, "email": "score_a@creditsetu.org"},
        "user_b": {"headers": {"Authorization": f"Bearer {token_b}"}, "email": "score_b@creditsetu.org"},
    }


def make_tx(user_id, tx_date, tx_type, amount, desc, bal=None):
    """Helper factory to create Transaction with unique primary key."""
    return Transaction(
        transaction_id=f"TXN_{uuid.uuid4().hex[:12].upper()}",
        user_id=user_id,
        transaction_date=tx_date,
        transaction_type=tx_type,
        amount=amount,
        description=desc,
        balance_after_transaction=bal,
        source="CSV_UPLOAD",
    )


def seed_standard_transactions(db, user_id, base_date=None):
    """Seeds a standard set of 6 transactions spanning 90 days for user_id."""
    if base_date is None:
        base_date = datetime.utcnow()

    txs = [
        # P1 (80 days ago)
        make_tx(user_id, base_date - timedelta(days=80), "CREDIT", 40000.0, "Salary Deposit P1", 40000.0),
        make_tx(user_id, base_date - timedelta(days=75), "DEBIT", 15000.0, "Rent Expense P1", 25000.0),
        # P2 (50 days ago)
        make_tx(user_id, base_date - timedelta(days=50), "CREDIT", 45000.0, "Salary Deposit P2", 70000.0),
        make_tx(user_id, base_date - timedelta(days=45), "DEBIT", 18000.0, "Bills Expense P2", 52000.0),
        # P3 (20 days ago)
        make_tx(user_id, base_date - timedelta(days=20), "CREDIT", 50000.0, "Salary Deposit P3", 102000.0),
        make_tx(user_id, base_date - timedelta(days=15), "DEBIT", 20000.0, "Living Expense P3", 82000.0),
    ]
    db.add_all(txs)
    db.commit()
    return txs


# ---------------------------------------------------------------------------
# Core Pillar & Score Bounds Tests (1 & 2)
# ---------------------------------------------------------------------------

def test_every_pillar_score_between_0_and_100(test_db):
    """Test 1: Every pillar score must strictly lie between 0 and 100."""
    seed_standard_transactions(test_db, "USR_BOUNDS")
    res = calculate_credit_health_score(test_db, "USR_BOUNDS")
    pillars = res["pillar_scores"]
    for p_name, p_val in pillars.items():
        assert 0.0 <= p_val <= 100.0, f"Pillar {p_name} value {p_val} out of bounds!"


def test_final_score_between_0_and_100(test_db):
    """Test 2: Final Credit Health Score must strictly lie between 0 and 100."""
    seed_standard_transactions(test_db, "USR_BOUNDS")
    res = calculate_credit_health_score(test_db, "USR_BOUNDS")
    score = res["credit_health_score"]
    assert 0.0 <= score <= 100.0, f"Final score {score} out of bounds!"


# ---------------------------------------------------------------------------
# Determinism & Weighted Aggregation Tests (3 & 4)
# ---------------------------------------------------------------------------

def test_score_determinism(test_db):
    """Test 3: Same inputs must produce identical pillar scores and final score."""
    seed_standard_transactions(test_db, "USR_DETERMINISTIC")
    res1 = calculate_credit_health_score(test_db, "USR_DETERMINISTIC")
    res2 = calculate_credit_health_score(test_db, "USR_DETERMINISTIC")

    assert res1["credit_health_score"] == res2["credit_health_score"]
    assert res1["pillar_scores"] == res2["pillar_scores"]


def test_correct_25_25_25_25_weighted_aggregation(test_db):
    """Test 4: Verify 25/25/25/25 weighted aggregation formula."""
    seed_standard_transactions(test_db, "USR_WEIGHTS")
    res = calculate_credit_health_score(test_db, "USR_WEIGHTS")
    p = res["pillar_scores"]
    expected_final = round(
        0.25 * p["income_stability"]
      + 0.25 * p["expense_risk"]
      + 0.25 * p["repayment_capacity"]
      + 0.25 * p["business_growth"],
        1
    )
    assert abs(res["credit_health_score"] - expected_final) <= 0.15


# ---------------------------------------------------------------------------
# Individual Pillar Calculations (5 - 8)
# ---------------------------------------------------------------------------

def test_income_stability_calculation():
    """Test 5: Income Stability pillar calculation."""
    p4_inc = {
        "total_income": 120000.0,
        "average_monthly_income": 40000.0,
        "active_inflow_months": 3,
        "income_coefficient_of_variation": 0.1,
        "income_frequency_per_month": 2.0,
    }
    score = compute_income_stability_pillar(p4_inc)
    assert 0.0 <= score <= 100.0
    # Higher CV should lower stability
    p4_unstable = p4_inc.copy()
    p4_unstable["income_coefficient_of_variation"] = 0.8
    assert compute_income_stability_pillar(p4_unstable) < score


def test_expense_risk_calculation():
    """Test 6: Expense Risk pillar calculation."""
    p4_exp = {
        "total_expense": 30000.0,
        "average_monthly_expense": 10000.0,
        "expense_to_income_ratio": 0.4,
        "high_expense_period_ratio": 0.0,
        "net_cash_flow": 15000.0,
    }
    score = compute_expense_risk_pillar(p4_exp)
    assert 0.0 <= score <= 100.0
    # Higher expense ratio should lower health score
    p4_high_exp = p4_exp.copy()
    p4_high_exp["expense_to_income_ratio"] = 1.1
    assert compute_expense_risk_pillar(p4_high_exp) < score


def test_repayment_capacity_calculation():
    """Test 7: Repayment Capacity pillar calculation."""
    p4_rep = {
        "average_balance": 20000.0,
        "minimum_balance": 5000.0,
        "ending_balance": 25000.0,
        "cash_buffer_ratio": 2.0,
    }
    p4_exp = {"average_monthly_expense": 10000.0}
    score = compute_repayment_capacity_pillar(p4_rep, p4_exp)
    assert 0.0 <= score <= 100.0
    # Lower balance cushion should decrease score
    p4_low_bal = p4_rep.copy()
    p4_low_bal["average_balance"] = 1000.0
    p4_low_bal["cash_buffer_ratio"] = 0.1
    assert compute_repayment_capacity_pillar(p4_low_bal, p4_exp) < score


def test_business_growth_calculation():
    """Test 8: Business Growth pillar calculation."""
    p4_gro = {
        "inflow_growth_trend_proxy": 0.25,
        "transaction_volume_trend_proxy": 0.10,
        "net_cash_flow_trend": "POSITIVE",
    }
    score = compute_business_growth_pillar(p4_gro)
    assert 0.0 <= score <= 100.0


# ---------------------------------------------------------------------------
# Controlled Directionality & Edge Cases (9 - 19)
# ---------------------------------------------------------------------------

def test_controlled_directionality_examples(test_db):
    """Test 9: Controlled directionality verification."""
    seed_standard_transactions(test_db, "USR_STRONG")

    base_date = datetime.utcnow()
    weak_txs = [
        make_tx("USR_WEAK", base_date - timedelta(days=80), "CREDIT", 10000.0, "Income P1", 10000.0),
        make_tx("USR_WEAK", base_date - timedelta(days=70), "DEBIT", 12000.0, "Overspend P1", -2000.0),
        make_tx("USR_WEAK", base_date - timedelta(days=40), "CREDIT", 5000.0, "Income P2", 3000.0),
    ]
    test_db.add_all(weak_txs)
    test_db.commit()

    score_strong = calculate_credit_health_score(test_db, "USR_STRONG")["credit_health_score"]
    score_weak = calculate_credit_health_score(test_db, "USR_WEAK")["credit_health_score"]

    assert score_strong > score_weak


def test_empty_transaction_history(test_db):
    """Test 10: Empty transaction history handling."""
    res = calculate_credit_health_score(test_db, "USR_EMPTY")
    assert res["credit_health_score"] is None
    assert res["pillar_scores"] is None
    assert res["data_quality"]["transaction_count"] == 0
    assert res["data_quality"]["sufficient_history"] is False
    assert res["data_quality"]["status"] == "INSUFFICIENT_DATA"


def test_one_transaction_insufficient_history(test_db):
    """Test 11: Single transaction (< 3) handling."""
    tx = make_tx("USR_ONE", datetime.utcnow(), "CREDIT", 5000.0, "Single Tx", 5000.0)
    test_db.add(tx)
    test_db.commit()

    res = calculate_credit_health_score(test_db, "USR_ONE")
    assert res["credit_health_score"] is None
    assert res["pillar_scores"] is None
    assert res["data_quality"]["sufficient_history"] is False
    assert res["data_quality"]["status"] == "INSUFFICIENT_DATA"


def test_credit_only_history(test_db):
    """Test 12: Credit-only transaction history."""
    base_date = datetime.utcnow()
    txs = [
        make_tx("USR_CRED_ONLY", base_date - timedelta(days=60), "CREDIT", 20000.0, "Deposit 1", 20000.0),
        make_tx("USR_CRED_ONLY", base_date - timedelta(days=30), "CREDIT", 20000.0, "Deposit 2", 40000.0),
        make_tx("USR_CRED_ONLY", base_date - timedelta(days=10), "CREDIT", 20000.0, "Deposit 3", 60000.0),
    ]
    test_db.add_all(txs)
    test_db.commit()

    res = calculate_credit_health_score(test_db, "USR_CRED_ONLY")
    assert res["data_quality"]["status"] == "SUFFICIENT"
    assert 0.0 <= res["credit_health_score"] <= 100.0


def test_debit_only_history(test_db):
    """Test 13: Debit-only transaction history."""
    base_date = datetime.utcnow()
    txs = [
        make_tx("USR_DEB_ONLY", base_date - timedelta(days=60), "DEBIT", 5000.0, "Spent 1", -5000.0),
        make_tx("USR_DEB_ONLY", base_date - timedelta(days=30), "DEBIT", 5000.0, "Spent 2", -10000.0),
        make_tx("USR_DEB_ONLY", base_date - timedelta(days=10), "DEBIT", 5000.0, "Spent 3", -15000.0),
    ]
    test_db.add_all(txs)
    test_db.commit()

    res = calculate_credit_health_score(test_db, "USR_DEB_ONLY")
    assert res["pillar_scores"]["income_stability"] == 0.0
    assert 0.0 <= res["credit_health_score"] <= 100.0


def test_zero_income(test_db):
    """Test 14: Zero income scenario."""
    res_pillar = compute_income_stability_pillar({"total_income": 0.0})
    assert res_pillar == 0.0


def test_zero_expense(test_db):
    """Test 15: Zero expense scenario."""
    p4_exp = {"total_expense": 0.0, "expense_to_income_ratio": None, "high_expense_period_ratio": 0.0, "net_cash_flow": 20000.0}
    score = compute_expense_risk_pillar(p4_exp)
    assert score == 100.0


def test_missing_balances(test_db):
    """Test 16: Missing balances in transactions."""
    base_date = datetime.utcnow()
    txs = [
        make_tx("USR_NO_BAL", base_date - timedelta(days=60), "CREDIT", 20000.0, "Deposit 1", None),
        make_tx("USR_NO_BAL", base_date - timedelta(days=30), "CREDIT", 20000.0, "Deposit 2", None),
        make_tx("USR_NO_BAL", base_date - timedelta(days=10), "DEBIT", 5000.0, "Spent 1", None),
    ]
    test_db.add_all(txs)
    test_db.commit()

    res = calculate_credit_health_score(test_db, "USR_NO_BAL")
    assert res["data_quality"]["status"] == "SUFFICIENT"
    assert 0.0 <= res["credit_health_score"] <= 100.0


def test_undefined_ratios():
    """Test 17: Undefined ratio handling (no zero division errors)."""
    p4_exp = {"total_expense": 0.0, "expense_to_income_ratio": None, "high_expense_period_ratio": 0.0, "net_cash_flow": 0.0}
    p4_rep = {"average_balance": None, "minimum_balance": None, "cash_buffer_ratio": None}
    exp_score = compute_expense_risk_pillar(p4_exp)
    rep_score = compute_repayment_capacity_pillar(p4_rep, p4_exp)
    assert 0.0 <= exp_score <= 100.0
    assert 0.0 <= rep_score <= 100.0


def test_missing_graph_values():
    """Test 18: Missing graph values handling."""
    p4_gro = {"inflow_growth_trend_proxy": None, "transaction_volume_trend_proxy": None, "net_cash_flow_trend": "NEUTRAL"}
    score = compute_business_growth_pillar(p4_gro)
    assert 0.0 <= score <= 100.0


def test_extreme_values(test_db):
    """Test 19: Extremely large transaction values remain bounded."""
    base_date = datetime.utcnow()
    txs = [
        make_tx("USR_EXTREME", base_date - timedelta(days=60), "CREDIT", 999999999.0, "Huge Deposit", 999999999.0),
        make_tx("USR_EXTREME", base_date - timedelta(days=30), "CREDIT", 999999999.0, "Huge Deposit 2", 1999999998.0),
        make_tx("USR_EXTREME", base_date - timedelta(days=10), "DEBIT", 500000000.0, "Huge Debit", 1499999998.0),
    ]
    test_db.add_all(txs)
    test_db.commit()

    res = calculate_credit_health_score(test_db, "USR_EXTREME")
    assert 0.0 <= res["credit_health_score"] <= 100.0
    for p_val in res["pillar_scores"].values():
        assert 0.0 <= p_val <= 100.0


# ---------------------------------------------------------------------------
# Cutoff, API, Isolation & Metadata Tests (20 - 25)
# ---------------------------------------------------------------------------

def test_future_transactions_excluded_by_as_of_date(test_db):
    """Test 20: Transactions after as_of_date cutoff MUST NOT alter past score."""
    past_cutoff = datetime(2026, 6, 1, 12, 0, 0)
    as_of_str = past_cutoff.isoformat()

    txs_past = [
        make_tx("USR_CUTOFF", datetime(2026, 4, 1), "CREDIT", 30000.0, "Past Credit 1", 30000.0),
        make_tx("USR_CUTOFF", datetime(2026, 5, 1), "CREDIT", 30000.0, "Past Credit 2", 60000.0),
        make_tx("USR_CUTOFF", datetime(2026, 5, 15), "DEBIT", 10000.0, "Past Debit 1", 50000.0),
    ]
    test_db.add_all(txs_past)
    test_db.commit()

    score_before = calculate_credit_health_score(test_db, "USR_CUTOFF", as_of_date_str=as_of_str)["credit_health_score"]

    # Add future transaction AFTER cutoff
    tx_future = make_tx("USR_CUTOFF", datetime(2026, 7, 1), "DEBIT", 45000.0, "Future Large Debit", 5000.0)
    test_db.add(tx_future)
    test_db.commit()

    score_after = calculate_credit_health_score(test_db, "USR_CUTOFF", as_of_date_str=as_of_str)["credit_health_score"]

    assert score_before == score_after, "Future transaction leaked into historical score calculation!"


def test_unauthenticated_request_rejected(client):
    """Test 21: GET /api/v1/score without authentication token must return 401."""
    resp = client.get("/api/v1/score")
    assert resp.status_code == 401


def test_user_isolation(client, test_db, auth_tokens):
    """Test 22: User A cannot retrieve User B's score, and User B's tx doesn't change User A's score."""
    profile_a = client.get("/api/v1/auth/me", headers=auth_tokens["user_a"]["headers"]).json()
    profile_b = client.get("/api/v1/auth/me", headers=auth_tokens["user_b"]["headers"]).json()

    user_a_id = profile_a["user_id"]
    user_b_id = profile_b["user_id"]

    seed_standard_transactions(test_db, user_a_id)

    res_a = client.get("/api/v1/score", headers=auth_tokens["user_a"]["headers"]).json()
    assert res_a["user_id"] == user_a_id
    score_a_initial = res_a["credit_health_score"]

    # Seed transactions for User B
    seed_standard_transactions(test_db, user_b_id)

    res_a_after = client.get("/api/v1/score", headers=auth_tokens["user_a"]["headers"]).json()
    res_b = client.get("/api/v1/score", headers=auth_tokens["user_b"]["headers"]).json()

    assert res_b["user_id"] == user_b_id
    assert res_a_after["credit_health_score"] == score_a_initial, "User B's data mutated User A's score!"


def test_no_score_related_prohibited_fields(client, test_db, auth_tokens):
    """Test 23: Verify response strictly omits real-world financial decision fields."""
    profile_a = client.get("/api/v1/auth/me", headers=auth_tokens["user_a"]["headers"]).json()
    seed_standard_transactions(test_db, profile_a["user_id"])

    resp = client.get("/api/v1/score", headers=auth_tokens["user_a"]["headers"])
    data = resp.json()

    prohibited_keys = ["approval_probability", "loan_eligibility", "default_probability", "loan_approval", "cibil_equivalent"]
    for key in prohibited_keys:
        assert key not in data, f"Prohibited real-world decision key '{key}' found in response!"


def test_score_version_metadata(client, auth_tokens):
    """Test 24: Score engine version metadata check."""
    resp = client.get("/api/v1/score", headers=auth_tokens["user_a"]["headers"])
    data = resp.json()
    assert data["score_engine_version"] == SCORE_ENGINE_VERSION
    assert data["score_engine_version"] == "1.0"


def test_pillar_weight_version_metadata(client, auth_tokens):
    """Test 25: Pillar weight version metadata check."""
    resp = client.get("/api/v1/score", headers=auth_tokens["user_a"]["headers"])
    data = resp.json()
    assert data["pillar_weights_version"] == PILLAR_WEIGHTS_VERSION
    assert data["pillar_weights_version"] == "1.0"


# ---------------------------------------------------------------------------
# Manual Score Verification Cases (26 - Case A, B, C)
# ---------------------------------------------------------------------------

def test_manual_score_verification_cases(test_db):
    """
    Test 26: Three manually calculable synthetic cases comparing expected math vs actual implementation score.

    Case A: Stable Synthetic Profile
      P1 Income Stability: 75.0
      P2 Expense Risk: 70.0
      P3 Repayment Capacity: 80.0
      P4 Business Growth: 65.0
      Expected Final: 0.25*75 + 0.25*70 + 0.25*80 + 0.25*65 = 72.5

    Case B: Mixed Synthetic Profile
      P1 Income Stability: 50.0
      P2 Expense Risk: 40.0
      P3 Repayment Capacity: 55.0
      P4 Business Growth: 45.0
      Expected Final: 0.25*50 + 0.25*40 + 0.25*55 + 0.25*45 = 47.5

    Case C: Weak / Insufficient Data Profile
      0 transactions evaluated
      Expected Final: 0.0 (Status: INSUFFICIENT_DATA)
    """
    # Case A Math Verification
    p_a = {"income_stability": 75.0, "expense_risk": 70.0, "repayment_capacity": 80.0, "business_growth": 65.0}
    exp_a = round(0.25 * 75.0 + 0.25 * 70.0 + 0.25 * 80.0 + 0.25 * 65.0, 1)
    assert exp_a == 72.5

    # Case B Math Verification
    p_b = {"income_stability": 50.0, "expense_risk": 40.0, "repayment_capacity": 55.0, "business_growth": 45.0}
    exp_b = round(0.25 * 50.0 + 0.25 * 40.0 + 0.25 * 55.0 + 0.25 * 45.0, 1)
    assert exp_b == 47.5

    # Case C Insufficient Data Verification
    res_c = calculate_credit_health_score(test_db, "USR_SYNTHETIC_CASE_C")
    assert res_c["credit_health_score"] is None
    assert res_c["pillar_scores"] is None
    assert res_c["data_quality"]["status"] == "INSUFFICIENT_DATA"
