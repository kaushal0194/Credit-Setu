"""
CreditSetu Phase 9 CreditBot Engine Test Suite
================================================
Tests for CreditBot role authorization, grounded answer generation,
insufficient data handling, and governance disclaimers.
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

    # END_USER
    end_user = User(
        user_id="USR_BOT_USER_01",
        email="botuser@creditsetu.org",
        full_name="Anil Kumar",
        hashed_password=hash_password("userpass123"),
        role="END_USER",
    )
    # LENDER
    lender = User(
        user_id="USR_BOT_LENDER_01",
        email="botlender@nbfc.org",
        full_name="Sanjay Lender",
        hashed_password=hash_password("lenderpass123"),
        role="LENDER",
    )
    db.add_all([end_user, lender])
    db.commit()

    # Ingest 3 transactions for END_USER
    t1 = Transaction(
        transaction_id="TX_BOT_1",
        user_id="USR_BOT_USER_01",
        transaction_date=datetime.fromisoformat("2026-03-01T10:00:00"),
        transaction_type="CREDIT",
        amount=30000.0,
        description="Vendor Settlement",
        balance_after_transaction=30000.0,
    )
    t2 = Transaction(
        transaction_id="TX_BOT_2",
        user_id="USR_BOT_USER_01",
        transaction_date=datetime.fromisoformat("2026-03-02T11:00:00"),
        transaction_type="DEBIT",
        amount=10000.0,
        description="Inventory Stock",
        balance_after_transaction=20000.0,
    )
    t3 = Transaction(
        transaction_id="TX_BOT_3",
        user_id="USR_BOT_USER_01",
        transaction_date=datetime.fromisoformat("2026-03-03T12:00:00"),
        transaction_type="CREDIT",
        amount=15000.0,
        description="Daily Retail Sales",
        balance_after_transaction=35000.0,
    )
    db.add_all([t1, t2, t3])
    db.commit()


    yield
    db.close()


def get_token_for_user(user_id: str, role: str, email: str) -> str:
    return create_access_token(data={"sub": user_id, "role": role, "email": email})


class TestCreditBotSecurityAndAuthorization:
    def test_unauthenticated_chat_rejected(self):
        res = client.post("/api/v1/creditbot/chat", json={"message": "What is my score?"})
        assert res.status_code == 401

    def test_end_user_querying_other_user_data_rejected(self):
        token = get_token_for_user("USR_BOT_USER_01", "END_USER", "botuser@creditsetu.org")
        res = client.post(
            "/api/v1/creditbot/chat",
            json={"message": "What is score?", "applicant_id": "USR_OTHER_USER"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 403
        assert "Access denied" in res.json()["detail"]

    def test_lender_querying_non_existent_applicant_returns_404(self):
        token = get_token_for_user("USR_BOT_LENDER_01", "LENDER", "botlender@nbfc.org")
        res = client.post(
            "/api/v1/creditbot/chat",
            json={"message": "What is score?", "applicant_id": "USR_NON_EXISTENT"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 404


class TestCreditBotQueriesAndGovernance:
    def test_end_user_queries_own_score(self):
        token = get_token_for_user("USR_BOT_USER_01", "END_USER", "botuser@creditsetu.org")
        res = client.post(
            "/api/v1/creditbot/chat",
            json={"message": "What is my Credit Health Score?"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert "Credit Health Score" in data["answer"]
        assert data["category"] == "SCORE_OVERVIEW"
        assert "governance_disclosure" in data

    def test_lender_queries_applicant_score(self):
        token = get_token_for_user("USR_BOT_LENDER_01", "LENDER", "botlender@nbfc.org")
        res = client.post(
            "/api/v1/creditbot/chat",
            json={"message": "What is the applicant's Credit Health Score?", "applicant_id": "USR_BOT_USER_01"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert "USR_BOT_USER_01" in data["answer"] or "Anil Kumar" in data["answer"]

    def test_creditbot_ml_inclusion_question_returns_governance_no(self):
        token = get_token_for_user("USR_BOT_LENDER_01", "LENDER", "botlender@nbfc.org")
        res = client.post(
            "/api/v1/creditbot/chat",
            json={"message": "Is ML included in the final score?", "applicant_id": "USR_BOT_USER_01"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert "strictly EXCLUDED" in data["answer"]

    def test_creditbot_governance_approval_rejection_disclaimer(self):
        token = get_token_for_user("USR_BOT_USER_01", "END_USER", "botuser@creditsetu.org")
        res = client.post(
            "/api/v1/creditbot/chat",
            json={"message": "Is my loan approved?"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert "CreditSetu does NOT automatically approve or reject loans" in data["answer"]
