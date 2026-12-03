"""
CreditSetu Phase 10 – End-to-End Integration & Security Test Suite
=====================================================================
Comprehensive tests covering complete end-to-end flow:
1. User registration & JWT authentication
2. Transaction CSV upload & validation
3. Feature engineering (Phase 4)
4. Transaction graph engine (Phase 5)
5. ML model prediction (Phase 6)
6. Credit Health Score calculation (Phase 7)
7. SHAP explanations & Counterfactual sensitivity analysis (Phase 8 - GET & POST)
8. Lender Dashboard & Applicant 360° report (Phase 9)
9. Lender underwriting decision verdict submission
10. CreditBot conversational assistant (Phase 9)
11. Security & authorization isolation (END_USER vs LENDER role protection, IDOR prevention)
12. CSV schema validation error handling
"""

import io
import pytest
from fastapi.testclient import TestClient
from main import app
from db.database import Base, engine, SessionLocal

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_database():
    """Reset database tables before each test execution."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def test_phase10_complete_end_to_end_workflow():
    """Tests the full user lifecycle from registration to lender verdict and CreditBot chat."""
    
    # 1. Register User
    reg_user_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "applicant10@creditsetu.org",
            "full_name": "Ramesh Kumar",
            "password": "Password123!",
            "role": "END_USER",
        },
    )
    assert reg_user_resp.status_code == 201
    user_data = reg_user_resp.json()
    user_id = user_data["user_id"]

    # 2. Provision Lender via administrative helper (public registration restricts to END_USER)
    from repositories.sqlite_repo import SQLiteRepository
    from scripts.create_lender import create_lender_account

    _db = SessionLocal()
    try:
        lender_user = create_lender_account(
            repo=SQLiteRepository(_db),
            email="underwriter10@nbfcbank.com",
            full_name="Senior Underwriter",
            password="LenderPass123!",
        )
        assert lender_user.role == "LENDER"
    finally:
        _db.close()

    # 3. Login User
    login_user_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "applicant10@creditsetu.org", "password": "Password123!"},
    )
    assert login_user_resp.status_code == 200
    user_token = login_user_resp.json()["access_token"]
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # 4. Login Lender
    login_lender_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "underwriter10@nbfcbank.com", "password": "LenderPass123!"},
    )
    assert login_lender_resp.status_code == 200
    lender_token = login_lender_resp.json()["access_token"]
    lender_headers = {"Authorization": f"Bearer {lender_token}"}

    # 5. Upload Valid CSV
    valid_csv_content = (
        "transaction_id,transaction_date,transaction_type,amount,description,balance_after_transaction\n"
        "P10_TX_1,2026-07-01T10:00:00,CREDIT,25000.00,Monthly Merchant Payout,25000.00\n"
        "P10_TX_2,2026-07-15T14:30:00,DEBIT,4500.00,Inventory Restock,20500.00\n"
        "P10_TX_3,2026-08-01T09:15:00,CREDIT,30000.00,UPI Retail Sales Deposit,50500.00\n"
        "P10_TX_4,2026-08-10T16:20:00,DEBIT,6000.00,Shop Utilities & Rent,44500.00\n"
        "P10_TX_5,2026-09-01T11:00:00,CREDIT,28000.00,Digital Settlement,72500.00\n"
    )
    upload_resp = client.post(
        "/api/v1/transactions/upload-csv",
        files={"file": ("transactions.csv", io.BytesIO(valid_csv_content.encode("utf-8")), "text/csv")},
        headers=user_headers,
    )
    assert upload_resp.status_code == 201
    assert upload_resp.json()["accepted_rows"] == 5

    # 6. Retrieve User Transactions
    tx_resp = client.get("/api/v1/transactions", headers=user_headers)
    assert tx_resp.status_code == 200
    assert len(tx_resp.json()) == 5

    # 7. Check Phase 4 Features
    feat_resp = client.get("/api/v1/features", headers=user_headers)
    assert feat_resp.status_code == 200
    assert feat_resp.json()["data_quality"]["sufficient_history"] is True

    # 8. Check Phase 5 Graph Features
    graph_resp = client.get("/api/v1/graph-features", headers=user_headers)
    assert graph_resp.status_code == 200

    # 9. Check Phase 6 ML Prediction
    ml_resp = client.post("/api/v1/ml/predict", headers=user_headers)
    assert ml_resp.status_code == 200
    assert "xgboost_output" in ml_resp.json()
    assert "isolation_forest_output" in ml_resp.json()

    # 10. Check Phase 7 Credit Health Score
    score_resp = client.get("/api/v1/score", headers=user_headers)
    assert score_resp.status_code == 200
    score_data = score_resp.json()
    assert score_data["data_quality"]["status"] == "SUFFICIENT"
    assert 0 <= score_data["credit_health_score"] <= 100

    # 11. Check Phase 8 SHAP Explanations (GET & POST)
    from datetime import datetime, timezone

    fixed_as_of = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    shap_get_resp = client.get(f"/api/v1/explain/shap?as_of_date={fixed_as_of}", headers=user_headers)
    assert shap_get_resp.status_code == 200

    shap_post_resp = client.post(f"/api/v1/explain/shap?as_of_date={fixed_as_of}", headers=user_headers)
    assert shap_post_resp.status_code == 200
    assert shap_post_resp.json() == shap_get_resp.json()

    # 12. Check Phase 8 Counterfactuals (GET & POST)
    cf_get_resp = client.get(f"/api/v1/explain/counterfactuals?as_of_date={fixed_as_of}", headers=user_headers)
    assert cf_get_resp.status_code == 200

    cf_post_resp = client.post(f"/api/v1/explain/counterfactuals?as_of_date={fixed_as_of}", headers=user_headers)
    assert cf_post_resp.status_code == 200
    assert cf_post_resp.json() == cf_get_resp.json()

    # 13. Create Loan Application (as user via initial verdict setup or lender query)
    # Lender views applicants list
    applicants_resp = client.get("/api/v1/lender/applicants", headers=lender_headers)
    assert applicants_resp.status_code == 200
    assert len(applicants_resp.json()["applicants"]) >= 1

    # Lender views 360° detail report
    detail_resp = client.get(f"/api/v1/lender/applicants/{user_id}", headers=lender_headers)
    assert detail_resp.status_code == 200
    report = detail_resp.json()
    assert report["user_id"] == user_id
    assert report["credit_health_score"]["credit_health_score"] is not None

    # Get application ID
    app_id = report["loan_application"]["application_id"]

    # Lender submits Underwriting Verdict
    verdict_resp = client.post(
        f"/api/v1/lender/applications/{app_id}/verdict",
        json={
            "status": "APPROVED",
            "assigned_credit_limit": 50000.0,
            "underwriter_notes": "Strong cash balance and consistent business growth.",
        },
        headers=lender_headers,
    )
    assert verdict_resp.status_code == 200
    assert verdict_resp.json()["status"] == "APPROVED"
    assert verdict_resp.json()["assigned_credit_limit"] == 50000.0

    # 14. CreditBot Assistant Chat
    bot_resp = client.post(
        "/api/v1/creditbot/chat",
        json={"message": "What is my Credit Health Score?"},
        headers=user_headers,
    )
    assert bot_resp.status_code == 200
    assert "Credit Health Score" in bot_resp.json()["answer"]


def test_phase10_security_and_authorization_isolation():
    """Verifies RBAC security and role isolation rules."""
    
    # Register normal user
    reg_user = client.post(
        "/api/v1/auth/register",
        json={
            "email": "normaluser10@creditsetu.org",
            "full_name": "Normal User",
            "password": "Password123!",
            "role": "END_USER",
        },
    )
    user_token = client.post(
        "/api/v1/auth/login",
        json={"email": "normaluser10@creditsetu.org", "password": "Password123!"},
    ).json()["access_token"]
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # 1. Normal user MUST be forbidden from lender endpoints
    lender_applicants_resp = client.get("/api/v1/lender/applicants", headers=user_headers)
    assert lender_applicants_resp.status_code == 403

    lender_applications_resp = client.get("/api/v1/lender/applications", headers=user_headers)
    assert lender_applications_resp.status_code == 403

    # 2. Unauthenticated request MUST be rejected
    unauth_resp = client.get("/api/v1/score")
    assert unauth_resp.status_code == 401

    # 3. Invalid JWT token MUST be rejected
    invalid_token_resp = client.get("/api/v1/score", headers={"Authorization": "Bearer invalid_jwt_token_123"})
    assert invalid_token_resp.status_code == 401


def test_phase10_csv_validation_errors():
    """Verifies strict CSV validation error handling."""
    
    reg_user = client.post(
        "/api/v1/auth/register",
        json={
            "email": "csvuser10@creditsetu.org",
            "full_name": "CSV User",
            "password": "Password123!",
            "role": "END_USER",
        },
    )
    user_token = client.post(
        "/api/v1/auth/login",
        json={"email": "csvuser10@creditsetu.org", "password": "Password123!"},
    ).json()["access_token"]
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # 1. Missing columns
    bad_csv_columns = "transaction_id,amount\nTX1,1000\n"
    resp = client.post(
        "/api/v1/transactions/upload-csv",
        files={"file": ("bad.csv", io.BytesIO(bad_csv_columns.encode("utf-8")), "text/csv")},
        headers=user_headers,
    )
    assert resp.status_code == 400
    assert "missing required header columns" in resp.json()["detail"].lower()

    # 2. Empty CSV
    resp_empty = client.post(
        "/api/v1/transactions/upload-csv",
        files={"file": ("empty.csv", io.BytesIO(b""), "text/csv")},
        headers=user_headers,
    )
    assert resp_empty.status_code == 400

    # 3. Insufficient transactions behavior (score returns INSUFFICIENT_DATA status)
    few_csv = (
        "transaction_id,transaction_date,transaction_type,amount,description,balance_after_transaction\n"
        "T1,2026-09-01T10:00:00,CREDIT,1000.00,Initial,1000.00\n"
    )
    client.post(
        "/api/v1/transactions/upload-csv",
        files={"file": ("few.csv", io.BytesIO(few_csv.encode("utf-8")), "text/csv")},
        headers=user_headers,
    )
    score_resp = client.get("/api/v1/score", headers=user_headers)
    assert score_resp.status_code == 200
    assert score_resp.json()["data_quality"]["status"] == "INSUFFICIENT_DATA"
    assert score_resp.json()["credit_health_score"] is None
