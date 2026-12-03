"""
CreditSetu Phase 8 Test Suite – SHAP Explainability & Counterfactual Engine
===========================================================================
Comprehensive unit and integration tests covering:
  1. SHAP service model loading and feature schema verification
  2. SHAP contribution calculations, numeric types, and deterministic ranking
  3. Positive/negative direction mapping and explicit disclosures
  4. Non-mutation of Phase 7 Credit Health Score by SHAP operations
  5. Counterfactual baseline score consistency with Phase 7 engine
  6. Bounded feature modifications and safety constraint enforcement
  7. Insufficient data handling (transaction count < 3)
  8. Data isolation and JWT authentication security (401 on unauthenticated)
  9. Temporal cutoff (`as_of_date`) data leakage prevention
"""

import os
import uuid
import copy
import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Set JWT secret key for test environment BEFORE imports
os.environ["JWT_SECRET_KEY"] = os.getenv(
    "JWT_SECRET_KEY", "creditsetu_test_secret_key_2026_strict_security"
)

from db.database import Base, get_db
from main import app
from models.user import User
from models.transaction import Transaction
from core.security import hash_password, create_access_token
from services.explainability import (
    generate_shap_explanation,
    generate_counterfactual_analysis,
    EXPLAINABILITY_ENGINE_VERSION,
    COUNTERFACTUAL_ENGINE_VERSION,
)
from services.score_engine import calculate_credit_health_score
from ml.trainer import FEATURE_NAMES

# SQLite in-memory DB with StaticPool for test isolation
engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def test_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(test_db):
    def _override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def create_user_and_token(db, email: str = "user8@example.com", user_id: str = "TEST_USER_08"):
    user = User(
        user_id=user_id,
        email=email,
        hashed_password=hash_password("password123"),
        full_name="Phase8 Test User",
        role="END_USER",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(data={"sub": user.user_id, "role": user.role, "email": user.email})
    return user, token


def make_tx(user_id, tx_date, tx_type, amount, desc, bal=None):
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


def seed_transactions(db, user_id: str, count: int = 5):
    base_date = datetime(2026, 3, 15, 12, 0, 0)
    txs = [
        make_tx(user_id, base_date - timedelta(days=80), "CREDIT", 40000.0, "Salary P1", 40000.0),
        make_tx(user_id, base_date - timedelta(days=75), "DEBIT", 15000.0, "Rent P1", 25000.0),
        make_tx(user_id, base_date - timedelta(days=50), "CREDIT", 45000.0, "Salary P2", 70000.0),
        make_tx(user_id, base_date - timedelta(days=45), "DEBIT", 18000.0, "Bills P2", 52000.0),
        make_tx(user_id, base_date - timedelta(days=20), "CREDIT", 50000.0, "Salary P3", 102000.0),
        make_tx(user_id, base_date - timedelta(days=15), "DEBIT", 20000.0, "Expenses P3", 82000.0),
    ]
    db.add_all(txs[:count])
    db.commit()


# ---------------------------------------------------------------------------
# Test Cases 1 - 8: SHAP Service Tests
# ---------------------------------------------------------------------------

def test_01_shap_service_loads_correct_model(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    res = generate_shap_explanation(db=test_db, user_id=user.user_id)
    assert res["model_name"] == "xgboost_behavioral_v1"
    assert res["model_version"] == "1.0"


def test_02_shap_feature_schema_matches_phase6(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    res = generate_shap_explanation(db=test_db, user_id=user.user_id)
    ranked_names = [c["feature_name"] for c in res["ranked_contributions"]]
    assert len(ranked_names) == len(FEATURE_NAMES)
    assert set(ranked_names) == set(FEATURE_NAMES)


def test_03_shap_output_contains_expected_fields(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    res = generate_shap_explanation(db=test_db, user_id=user.user_id)
    assert "explainability_engine_version" in res
    assert "raw_prediction" in res
    assert "positive_class_probability" in res
    assert "base_value" in res
    assert "top_positive_contributors" in res
    assert "top_negative_contributors" in res
    assert "shap_disclosure" in res
    assert "dataset_disclosure" in res


def test_04_shap_contributions_are_numeric(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    res = generate_shap_explanation(db=test_db, user_id=user.user_id)
    for contrib in res["ranked_contributions"]:
        assert isinstance(contrib["shap_value"], float)
        assert isinstance(contrib["feature_value"], float)
    assert isinstance(res["base_value"], float)
    assert isinstance(res["positive_class_probability"], float)


def test_05_shap_ranking_is_deterministic(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    res1 = generate_shap_explanation(db=test_db, user_id=user.user_id)
    res2 = generate_shap_explanation(db=test_db, user_id=user.user_id)

    assert res1["raw_prediction"] == res2["raw_prediction"]
    assert res1["positive_class_probability"] == res2["positive_class_probability"]
    assert res1["base_value"] == res2["base_value"]

    names1 = [c["feature_name"] for c in res1["ranked_contributions"]]
    names2 = [c["feature_name"] for c in res2["ranked_contributions"]]
    assert names1 == names2


def test_06_shap_direction_calculated_correctly(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    res = generate_shap_explanation(db=test_db, user_id=user.user_id)
    for c in res["ranked_contributions"]:
        val = c["shap_value"]
        direction = c["direction"]
        if val > 0.0001:
            assert direction == "positive"
        elif val < -0.0001:
            assert direction == "negative"
        else:
            assert direction == "neutral"


def test_07_shap_does_not_alter_phase7_score(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    score_before = calculate_credit_health_score(db=test_db, user_id=user.user_id)
    generate_shap_explanation(db=test_db, user_id=user.user_id)
    score_after = calculate_credit_health_score(db=test_db, user_id=user.user_id)

    assert score_before["credit_health_score"] == score_after["credit_health_score"]
    assert score_before["pillar_scores"] == score_after["pillar_scores"]


def test_08_shap_explanation_does_not_mutate_transactions(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    tx_count_before = test_db.query(Transaction).filter_by(user_id=user.user_id).count()
    generate_shap_explanation(db=test_db, user_id=user.user_id)
    tx_count_after = test_db.query(Transaction).filter_by(user_id=user.user_id).count()

    assert tx_count_before == tx_count_after == 5


# ---------------------------------------------------------------------------
# Test Cases 9 - 18: Counterfactual Engine Tests
# ---------------------------------------------------------------------------

def test_09_counterfactual_baseline_matches_phase7_score(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    p7_score = calculate_credit_health_score(db=test_db, user_id=user.user_id)
    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)

    assert cf_res["baseline_score"] == p7_score["credit_health_score"]


def test_10_counterfactual_uses_existing_phase7_formulas(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    assert cf_res["score_engine_version"] == "1.0"
    for cf in cf_res["counterfactuals"]:
        assert cf["counterfactual_score"] > cf_res["baseline_score"]
        assert round(cf["counterfactual_score"] - cf_res["baseline_score"], 1) == cf["score_improvement"]


def test_11_counterfactual_changes_are_bounded(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    for cf in cf_res["counterfactuals"]:
        assert cf["constraint_status"] == "VALID_BOUNDED_CHANGE"
        if cf["changed_feature"] == "expense_to_income_ratio":
            assert cf["proposed_value"] >= 0.0
        elif cf["changed_feature"] == "active_inflow_months":
            assert cf["proposed_value"] <= 3
        elif cf["changed_feature"] == "cash_buffer_ratio":
            assert cf["proposed_value"] <= 3.0


def test_12_counterfactual_rejects_invalid_values(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    for cf in cf_res["counterfactuals"]:
        if isinstance(cf["proposed_value"], (int, float)):
            assert cf["proposed_value"] >= 0.0


def test_13_counterfactual_does_not_mutate_stored_data(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    txs_before = [float(t.amount) for t in test_db.query(Transaction).filter_by(user_id=user.user_id).all()]
    generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    txs_after = [float(t.amount) for t in test_db.query(Transaction).filter_by(user_id=user.user_id).all()]

    assert txs_before == txs_after


def test_14_future_transactions_excluded_in_counterfactuals(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    # Add a future transaction in April 2026
    future_tx = make_tx(user.user_id, datetime(2026, 4, 1, 10, 0, 0), "CREDIT", 100000.0, "Future Bonus", 200000.0)
    test_db.add(future_tx)
    test_db.commit()

    # Query with cutoff date as 2026-03-31
    cutoff = "2026-03-31T23:59:59"
    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id, as_of_date_str=cutoff)

    assert cf_res["as_of_date"] == cutoff
    p7_cutoff = calculate_credit_health_score(db=test_db, user_id=user.user_id, as_of_date_str=cutoff)
    assert cf_res["baseline_score"] == p7_cutoff["credit_health_score"]


def test_15_counterfactual_score_remains_between_0_and_100(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    for cf in cf_res["counterfactuals"]:
        assert 0.0 <= cf["counterfactual_score"] <= 100.0


def test_16_counterfactual_improvement_calculated_correctly(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    baseline = cf_res["baseline_score"]
    for cf in cf_res["counterfactuals"]:
        expected_delta = round(cf["counterfactual_score"] - baseline, 1)
        assert cf["score_improvement"] == expected_delta
        assert cf["score_improvement"] > 0


def test_17_minimal_change_behavior_is_deterministic(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)

    cf1 = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    cf2 = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)

    assert len(cf1["counterfactuals"]) == len(cf2["counterfactuals"])
    for a, b in zip(cf1["counterfactuals"], cf2["counterfactuals"]):
        assert a["changed_feature"] == b["changed_feature"]
        assert a["proposed_value"] == b["proposed_value"]
        assert a["counterfactual_score"] == b["counterfactual_score"]


def test_18_insufficient_data_returns_insufficient_data_status(test_db):
    user, _ = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=2)  # Only 2 transactions < 3 threshold

    cf_res = generate_counterfactual_analysis(db=test_db, user_id=user.user_id)
    assert cf_res["status"] == "INSUFFICIENT_DATA"
    assert cf_res["baseline_score"] is None
    assert cf_res["counterfactuals"] == []


# ---------------------------------------------------------------------------
# Test Cases 19 - 22: Security, API Isolation & Regression Tests
# ---------------------------------------------------------------------------

def test_19_user_isolation_enforced(test_db, client):
    user_a, token_a = create_user_and_token(test_db, email="userA8@example.com", user_id="USER_A_08")
    user_b, token_b = create_user_and_token(test_db, email="userB8@example.com", user_id="USER_B_08")
    seed_transactions(test_db, user_a.user_id, count=5)
    seed_transactions(test_db, user_b.user_id, count=3)

    # Calling SHAP endpoint with token A returns User A's data
    headers_a = {"Authorization": f"Bearer {token_a}"}
    response_a = client.get("/api/v1/explain/shap", headers=headers_a)
    assert response_a.status_code == 200
    assert response_a.json()["user_id"] == user_a.user_id

    # Calling Counterfactual endpoint with token B returns User B's data
    headers_b = {"Authorization": f"Bearer {token_b}"}
    response_b = client.get("/api/v1/explain/counterfactuals", headers=headers_b)
    assert response_b.status_code == 200
    assert response_b.json()["user_id"] == user_b.user_id


def test_20_unauthenticated_requests_return_401(client):
    res_shap = client.get("/api/v1/explain/shap")
    assert res_shap.status_code == 401

    res_cf = client.get("/api/v1/explain/counterfactuals")
    assert res_cf.status_code == 401


def test_21_phase7_score_remains_unchanged_after_explanation(test_db, client):
    user, token = create_user_and_token(test_db)
    seed_transactions(test_db, user.user_id, count=5)
    headers = {"Authorization": f"Bearer {token}"}

    # Fetch initial Phase 7 score
    score_res1 = client.get("/api/v1/score", headers=headers)
    assert score_res1.status_code == 200
    score1 = score_res1.json()["credit_health_score"]

    # Fetch Phase 8 explanations
    client.get("/api/v1/explain/shap", headers=headers)
    client.get("/api/v1/explain/counterfactuals", headers=headers)

    # Fetch Phase 7 score again
    score_res2 = client.get("/api/v1/score", headers=headers)
    assert score_res2.status_code == 200
    score2 = score_res2.json()["credit_health_score"]

    assert score1 == score2


def test_22_health_endpoint_reports_phase8(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["phase"] in ["8", "9", "10"]
    assert data["version"] in ["0.8.0", "0.9.0", "1.0.0"]



def test_23_counterfactual_manual_verification_math(test_db):
    """
    Test 23: Explicit mathematical verification of ETI counterfactual sub-score,
    Expense Risk pillar, final score, and delta matching documented report calculation.
    """
    from services.score_engine import (
        compute_expense_risk_pillar,
        compute_income_stability_pillar,
        compute_repayment_capacity_pillar,
        compute_business_growth_pillar,
        _clip,
        WEIGHT_INCOME_STABILITY,
        WEIGHT_EXPENSE_RISK,
        WEIGHT_REPAYMENT_CAPACITY,
        WEIGHT_BUSINESS_GROWTH,
    )

    # Documented manual verification feature vector
    p4_exp_base = {
        "expense_to_income_ratio": 0.85,
        "high_expense_period_ratio": 0.05555555555555558,
        "net_cash_flow": 0.0,
    }
    p4_exp_cf = {
        "expense_to_income_ratio": 0.65,
        "high_expense_period_ratio": 0.05555555555555558,
        "net_cash_flow": 0.0,
    }

    # ETI sub-score calculation
    s_eti_base = round(_clip((1.2 - 0.85) / 1.2, 0.0, 1.0) * 100.0, 1)  # 29.2
    s_eti_cf = round(_clip((1.2 - 0.65) / 1.2, 0.0, 1.0) * 100.0, 1)    # 45.8

    assert s_eti_base == 29.2
    assert s_eti_cf == 45.8

    # Expense Risk pillar calculation
    exp_pillar_base = compute_expense_risk_pillar(p4_exp_base)  # 55.0
    exp_pillar_cf = compute_expense_risk_pillar(p4_exp_cf)      # 61.7

    assert exp_pillar_base == 55.0
    assert exp_pillar_cf == 61.7

    # Final score calculation with fixed other pillars (65.0, 60.0, 70.0)
    s_inc, s_rep, s_gro = 65.0, 60.0, 70.0

    final_base = round(_clip(
        WEIGHT_INCOME_STABILITY * s_inc +
        WEIGHT_EXPENSE_RISK * exp_pillar_base +
        WEIGHT_REPAYMENT_CAPACITY * s_rep +
        WEIGHT_BUSINESS_GROWTH * s_gro
    , 0.0, 100.0), 1)

    final_cf = round(_clip(
        WEIGHT_INCOME_STABILITY * s_inc +
        WEIGHT_EXPENSE_RISK * exp_pillar_cf +
        WEIGHT_REPAYMENT_CAPACITY * s_rep +
        WEIGHT_BUSINESS_GROWTH * s_gro
    , 0.0, 100.0), 1)

    delta = round(final_cf - final_base, 1)

    assert final_base == 62.5
    assert final_cf == 64.2
    assert delta == 1.7

