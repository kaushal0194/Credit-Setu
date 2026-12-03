"""
CreditSetu Phase 9 Lender Portal Test Suite
=============================================
Tests for Lender RBAC authorization, applicant search/listing,
360° credit report assembly, and underwriting review workflow.
"""

import sys
import os
import pytest
from fastapi.testclient import TestClient

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from datetime import datetime
from main import app
from db.database import Base, engine, SessionLocal
from models.user import User
from models.transaction import Transaction
from models.application import LoanApplication
from core.security import hash_password, create_access_token

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    db.query(LoanApplication).delete()
    db.query(Transaction).delete()
    db.query(User).delete()
    db.commit()

    # Create Test END_USER Applicant 1
    applicant1 = User(
        user_id="USR_APP_TEST_001",
        email="applicant1@creditsetu.org",
        full_name="Ramesh Kumar",
        hashed_password=hash_password("password123"),
        role="END_USER",
    )
    # Create Test END_USER Applicant 2
    applicant2 = User(
        user_id="USR_APP_TEST_002",
        email="applicant2@creditsetu.org",
        full_name="Priya Sharma",
        hashed_password=hash_password("password123"),
        role="END_USER",
    )
    # Create Test LENDER User
    lender = User(
        user_id="USR_LENDER_TEST_01",
        email="lender@nbfc.org",
        full_name="Lender Underwriter Officer",
        hashed_password=hash_password("lenderpass123"),
        role="LENDER",
    )
    db.add_all([applicant1, applicant2, lender])
    db.commit()

    # Add sample transactions for Applicant 1
    t1 = Transaction(
        transaction_id="TX_P9_001",
        user_id="USR_APP_TEST_001",
        transaction_date=datetime.fromisoformat("2026-03-01T10:00:00"),
        transaction_type="CREDIT",
        amount=25000.0,
        description="UPI Merchant Credit Settlement",
        balance_after_transaction=50000.0,
        source="CSV_UPLOAD",
    )
    t2 = Transaction(
        transaction_id="TX_P9_002",
        user_id="USR_APP_TEST_001",
        transaction_date=datetime.fromisoformat("2026-03-02T11:00:00"),
        transaction_type="DEBIT",
        amount=8000.0,
        description="Wholesale Stock Purchase",
        balance_after_transaction=42000.0,
        source="CSV_UPLOAD",
    )
    t3 = Transaction(
        transaction_id="TX_P9_003",
        user_id="USR_APP_TEST_001",
        transaction_date=datetime.fromisoformat("2026-03-03T12:00:00"),
        transaction_type="CREDIT",
        amount=15000.0,
        description="Direct Store Sales Inflow",
        balance_after_transaction=57000.0,
        source="CSV_UPLOAD",
    )
    db.add_all([t1, t2, t3])
    db.commit()


    yield
    db.close()


def get_token_for_user(user_id: str, role: str, email: str) -> str:
    return create_access_token(data={"sub": user_id, "role": role, "email": email})


class TestLenderAuthorizationAndRBAC:
    def test_unauthenticated_request_rejected(self):
        res = client.get("/api/v1/lender/applicants")
        assert res.status_code == 401

    def test_end_user_access_to_lender_endpoint_rejected(self):
        token = get_token_for_user("USR_APP_TEST_001", "END_USER", "applicant1@creditsetu.org")
        res = client.get(
            "/api/v1/lender/applicants",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 403
        assert "Lender privileges required" in res.json()["detail"]

    def test_lender_access_to_lender_endpoint_allowed(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.get(
            "/api/v1/lender/applicants",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert "applicants" in data
        assert data["total_applicants"] == 2


class TestLenderApplicantSearchAndListing:
    def test_applicant_listing_returns_end_users_only(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.get(
            "/api/v1/lender/applicants",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        roles = [a["role"] for a in data["applicants"]]
        assert all(r == "END_USER" for r in roles)
        assert "LENDER" not in roles

    def test_applicant_search_by_name(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.get(
            "/api/v1/lender/applicants?search=Priya",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["total_applicants"] == 1
        assert data["applicants"][0]["full_name"] == "Priya Sharma"

    def test_unknown_applicant_360_returns_404(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.get(
            "/api/v1/lender/applicants/USR_NON_EXISTENT",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 404


class TestApplicant360ViewAndGovernance:
    def test_applicant_360_assembles_all_phases(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.get(
            "/api/v1/lender/applicants/USR_APP_TEST_001",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()

        # Check required Phase 4 to Phase 8 components
        assert data["user_id"] == "USR_APP_TEST_001"
        assert "behavioral_features" in data  # Phase 4
        assert "graph_features" in data       # Phase 5
        assert "ml_outputs" in data           # Phase 6
        assert "credit_health_score" in data   # Phase 7
        assert "shap_explanation" in data     # Phase 8
        assert "counterfactual_analysis" in data # Phase 8
        assert "loan_application" in data     # Phase 9
        assert "governance_disclosure" in data

    def test_governance_ml_outputs_not_added_to_score(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.get(
            "/api/v1/lender/applicants/USR_APP_TEST_001",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()

        score = data["credit_health_score"]["credit_health_score"]
        pillars = data["credit_health_score"]["pillar_scores"]
        expected_score = round(
            0.25 * pillars["income_stability"]
            + 0.25 * pillars["expense_risk"]
            + 0.25 * pillars["repayment_capacity"]
            + 0.25 * pillars["business_growth"],
            1
        )
        assert score == expected_score


class TestUnderwritingReviewWorkflow:
    def test_submit_valid_underwriting_verdict(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")

        # First fetch 360 view to ensure application object exists
        view_res = client.get(
            "/api/v1/lender/applicants/USR_APP_TEST_001",
            headers={"Authorization": f"Bearer {token}"},
        )
        app_id = view_res.json()["loan_application"]["application_id"]

        # Submit verdict
        verdict_payload = {
            "status": "APPROVED",
            "assigned_credit_limit": 75000.0,
            "underwriter_notes": "Strong cash flow buffer and low expense ratio.",
        }
        res = client.post(
            f"/api/v1/lender/applications/{app_id}/verdict",
            json=verdict_payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        updated_app = res.json()
        assert updated_app["status"] == "APPROVED"
        assert updated_app["assigned_credit_limit"] == 75000.0
        assert updated_app["underwriter_notes"] == "Strong cash flow buffer and low expense ratio."
        assert updated_app["lender_id"] == "USR_LENDER_TEST_01"

    def test_invalid_verdict_status_rejected(self):
        token = get_token_for_user("USR_LENDER_TEST_01", "LENDER", "lender@nbfc.org")
        res = client.post(
            "/api/v1/lender/applications/APP_FAKE/verdict",
            json={"status": "INVALID_STATUS"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 422  # Unprocessable Entity (Pydantic validation)
