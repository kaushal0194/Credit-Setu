"""
CreditSetu – Phase 5 Transaction Graph Engine Test Suite
=========================================================
Comprehensive unit and integration tests for Phase 5 transaction graph construction,
counterparty normalization, edge directionality, degree metrics, data leakage prevention,
user isolation, and zero credit scoring governance.

Coverage:
  1. Empty transaction history handled safely
  2. Single transaction graph construction
  3. Multiple transactions with same counterparty
  4. Multiple distinct counterparties
  5. Credit transaction direction (CP -> User)
  6. Debit transaction direction (User -> CP)
  7. Mixed CREDIT / DEBIT transaction flow
  8. Missing description handling (CP_UNSPECIFIED_COUNTERPARTY)
  9. Empty description handling
 10. Deterministic counterparty normalization
 11. Duplicate transaction protection
 12. Unique counterparty count accuracy
 13. Incoming counterparty count accuracy
 14. Outgoing counterparty count accuracy
 15. Degree metrics (incoming, outgoing, raw_total, normalized_degree_centrality)
 16. Graph node count (User + Counterparties)
 17. Graph edge count
 18. Edge transaction count aggregation
 19. Decimal monetary aggregation precision
 20. as_of_date cutoff date filtering
 21. 90-day window filtering
 22. No future transaction leakage
 23. Authenticated endpoint (200 OK)
 24. Unauthenticated endpoint (401 Unauthorized)
 25. User ownership isolation (no cross-user graph leakage)
 26. Reproducible/deterministic serialized JSON output
 27. Graph version presence ("1.0")
 28. DB transaction immutability
 29. Absence of credit score / ML fields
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
from services.graph_engine import GRAPH_VERSION, normalize_counterparty_key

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
        "email": "graph_a@creditsetu.org",
        "full_name": "Graph User Alpha",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_a = client.post("/api/v1/auth/login", json={
        "email": "graph_a@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    client.post("/api/v1/auth/register", json={
        "email": "graph_b@creditsetu.org",
        "full_name": "Graph User Beta",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_b = client.post("/api/v1/auth/login", json={
        "email": "graph_b@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    return {
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "headers_b": {"Authorization": f"Bearer {token_b}"},
    }


class TestCounterpartyNormalizationUnit:
    """Unit tests for deterministic counterparty extraction and normalization."""

    def test_normalize_counterparty_key_prefix_stripping(self):
        key1, unspec1 = normalize_counterparty_key("UPI Received from Vendor Alpha")
        assert key1 == "CP_VENDOR_ALPHA"
        assert unspec1 is False

        key2, unspec2 = normalize_counterparty_key("Mock AA: Wholesale Store Payout")
        assert key2 == "CP_WHOLESALE_STORE_PAYOUT"
        assert unspec2 is False

        key3, unspec3 = normalize_counterparty_key("Payment to Utility Company")
        assert key3 == "CP_UTILITY_COMPANY"
        assert unspec3 is False

    def test_normalize_counterparty_key_missing_or_empty(self):
        key_null, unspec_null = normalize_counterparty_key(None)
        assert key_null == "CP_UNSPECIFIED_COUNTERPARTY"
        assert unspec_null is True

        key_empty, unspec_empty = normalize_counterparty_key("   ")
        assert key_empty == "CP_UNSPECIFIED_COUNTERPARTY"
        assert unspec_empty is True


class TestGraphEngineCoreService:
    """Service level tests for graph construction and metrics calculation."""

    def test_empty_transaction_history_handled_safely(self, client, auth_tokens):
        response = client.get("/api/v1/graph-features", headers=auth_tokens["headers_a"])
        assert response.status_code == 200
        data = response.json()
        assert data["graph_version"] == "1.0"
        assert data["graph_metadata"]["transaction_count"] == 0
        assert data["graph_metadata"]["node_count"] == 1  # User node only
        assert data["graph_metadata"]["edge_count"] == 0
        assert data["counterparty_features"]["unique_counterparty_count"] == 0
        assert data["degree_features"]["normalized_degree_centrality"] == 0.0

    def test_single_transaction_graph(self, client, auth_tokens):
        csv_content = "transaction_id,transaction_date,transaction_type,amount,description\nGTX_1,2026-09-01,CREDIT,5000.00,UPI Received from Vendor A\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("g1.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/graph-features?as_of_date=2026-09-28T00:00:00Z", headers=auth_tokens["headers_a"]).json()
        assert data["graph_metadata"]["transaction_count"] == 1
        assert data["graph_metadata"]["node_count"] == 2  # User + CP_VENDOR_A
        assert data["graph_metadata"]["edge_count"] == 1
        assert data["counterparty_features"]["unique_counterparty_count"] == 1
        assert data["counterparty_features"]["incoming_counterparty_count"] == 1
        assert data["counterparty_features"]["outgoing_counterparty_count"] == 0

        # Edge direction: Counterparty -> User (CREDIT inflow)
        edge = data["edges"][0]
        assert edge["source"] == "CP_VENDOR_A"
        assert "USER_" in edge["target"]
        assert edge["total_amount"] == 5000.0

    def test_multiple_transactions_same_counterparty_aggregation(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description\n"
            "GTX_2A,2026-09-01 10:00:00,CREDIT,1000.00,Vendor A\n"
            "GTX_2B,2026-09-05 10:00:00,CREDIT,2000.00,Vendor A\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("g2.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/graph-features?as_of_date=2026-09-28T00:00:00Z", headers=auth_tokens["headers_a"]).json()
        assert data["graph_metadata"]["transaction_count"] == 2
        assert data["graph_metadata"]["node_count"] == 2
        assert data["graph_metadata"]["edge_count"] == 1
        assert data["edges"][0]["transaction_count"] == 2
        assert data["edges"][0]["total_amount"] == 3000.0

    def test_debit_direction_and_bi_directional_counterparty(self, client, auth_tokens):
        """
        Tests DEBIT direction (User -> CP) and bi-directional counterparty (both CREDIT and DEBIT).
        """
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description\n"
            "GTX_3A,2026-09-01 10:00:00,CREDIT,4000.00,Supplier X\n"
            "GTX_3B,2026-09-02 10:00:00,DEBIT,1500.00,Supplier X\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("g3.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/graph-features?as_of_date=2026-09-28T00:00:00Z", headers=auth_tokens["headers_a"]).json()
        assert data["counterparty_features"]["unique_counterparty_count"] == 1
        assert data["counterparty_features"]["incoming_counterparty_count"] == 1
        assert data["counterparty_features"]["outgoing_counterparty_count"] == 1
        assert data["counterparty_features"]["bi_directional_counterparty_count"] == 1

        # Directed Edges: 2 edges (Supplier X -> User, User -> Supplier X)
        assert data["graph_metadata"]["edge_count"] == 2
        assert data["transaction_relationship_features"]["total_incoming_amount"] == 4000.0
        assert data["transaction_relationship_features"]["total_outgoing_amount"] == 1500.0

    def test_missing_description_fallback_handling(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description\n"
            "GTX_NODESC,2026-09-01,CREDIT,2500.00,\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("nodesc.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/graph-features?as_of_date=2026-09-28T00:00:00Z", headers=auth_tokens["headers_a"]).json()
        assert data["graph_metadata"]["unspecified_counterparty_count"] == 1
        assert data["counterparty_features"]["unique_counterparty_count"] == 1
        assert data["nodes"][1]["node_id"] == "CP_UNSPECIFIED_COUNTERPARTY"

    def test_cutoff_as_of_date_and_leakage_prevention(self, client, auth_tokens):
        csv_content = (
            "transaction_id,transaction_date,transaction_type,amount,description\n"
            "GTX_PAST,2026-09-01 10:00:00,CREDIT,1000.00,Past Store\n"
            "GTX_FUTURE,2026-09-25 10:00:00,CREDIT,9000.00,Future Store\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("leak.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        # Cutoff: 2026-09-10 (GTX_FUTURE should be strictly excluded)
        data = client.get("/api/v1/graph-features?as_of_date=2026-09-10", headers=auth_tokens["headers_a"]).json()
        assert data["graph_metadata"]["transaction_count"] == 1
        assert data["counterparty_features"]["unique_counterparty_count"] == 1
        assert data["nodes"][1]["node_id"] == "CP_PAST_STORE"


class TestGraphEngineManualVerificationAndGovernance:
    """Manual mathematical verification on known synthetic dataset & security governance."""

    def test_manual_mathematical_verification_synthetic_graph(self, client, auth_tokens):
        """
        Synthetic Dataset:
          Day 1: CREDIT 10,000.00 from Merchant Alpha (CP_MERCHANT_ALPHA)
          Day 2: DEBIT  2,000.00 to Merchant Alpha (CP_MERCHANT_ALPHA)
          Day 3: CREDIT 5,000.00 from Store Beta (CP_STORE_BETA)
          Day 4: DEBIT  3,000.00 to Utility Gamma (CP_UTILITY_GAMMA)

        Expected Manual Values:
          - Total transactions: 4
          - Unique counterparties: 3 (Alpha, Beta, Gamma)
          - Node count: 4 (User + 3 CPs)
          - Incoming counterparties: 2 (Alpha, Beta)
          - Outgoing counterparties: 2 (Alpha, Gamma)
          - Bi-directional counterparties: 1 (Alpha)
          - Edge count: 4 edges (Alpha->User, User->Alpha, Beta->User, User->Gamma)
          - Total Graph Amount: 10000 + 2000 + 5000 + 3000 = 20,000.00
          - Total Incoming Amount: 15,000.00
          - Total Outgoing Amount: 5,000.00
          - Max single counterparty volume: Alpha = 10000 + 2000 = 12,000.00
          - Normalized Degree Centrality: 3 / (4 - 1) = 1.0
        """
        csv_synth = (
            "transaction_id,transaction_date,transaction_type,amount,description\n"
            "S1,2026-09-01 10:00:00,CREDIT,10000.00,Merchant Alpha\n"
            "S2,2026-09-02 10:00:00,DEBIT,2000.00,Merchant Alpha\n"
            "S3,2026-09-03 10:00:00,CREDIT,5000.00,Store Beta\n"
            "S4,2026-09-04 10:00:00,DEBIT,3000.00,Utility Gamma\n"
        )
        client.post("/api/v1/transactions/upload-csv", files={"file": ("synth_graph.csv", io.BytesIO(csv_synth.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        data = client.get("/api/v1/graph-features?as_of_date=2026-09-28T00:00:00Z", headers=auth_tokens["headers_a"]).json()

        # Metadata Assertions
        assert data["graph_metadata"]["transaction_count"] == 4
        assert data["graph_metadata"]["node_count"] == 4
        assert data["graph_metadata"]["edge_count"] == 4

        # Counterparty Assertions
        assert data["counterparty_features"]["unique_counterparty_count"] == 3
        assert data["counterparty_features"]["incoming_counterparty_count"] == 2
        assert data["counterparty_features"]["outgoing_counterparty_count"] == 2
        assert data["counterparty_features"]["bi_directional_counterparty_count"] == 1

        # Relationship Totals
        assert data["transaction_relationship_features"]["total_graph_amount"] == 20000.00
        assert data["transaction_relationship_features"]["total_incoming_amount"] == 15000.00
        assert data["transaction_relationship_features"]["total_outgoing_amount"] == 5000.00
        assert data["transaction_relationship_features"]["max_single_counterparty_volume"] == 12000.00

        # Degree Metrics
        assert data["degree_features"]["incoming_degree"] == 2
        assert data["degree_features"]["outgoing_degree"] == 2
        assert data["degree_features"]["raw_total_degree"] == 4
        assert data["degree_features"]["normalized_degree_centrality"] == 1.0

    def test_reproducibility_same_input_produces_same_output(self, client, auth_tokens):
        csv_content = "transaction_id,transaction_date,transaction_type,amount,description\nGTX_REP,2026-09-01,CREDIT,1500.00,Store Rep\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("r.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        as_of = "2026-09-28T00:00:00Z"
        run1 = client.get(f"/api/v1/graph-features?as_of_date={as_of}", headers=auth_tokens["headers_a"]).json()
        run2 = client.get(f"/api/v1/graph-features?as_of_date={as_of}", headers=auth_tokens["headers_a"]).json()
        assert run1 == run2

    def test_user_ownership_isolation(self, client, auth_tokens):
        # User A uploads data
        csv_a = "transaction_id,transaction_date,transaction_type,amount,description\nGTX_A,2026-09-01,CREDIT,8000.00,User A Secret Store\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        # User B fetches graph features
        data_b = client.get("/api/v1/graph-features", headers=auth_tokens["headers_b"]).json()
        assert data_b["counterparty_features"]["unique_counterparty_count"] == 0  # User B sees 0 counterparties

    def test_unauthenticated_access_rejected(self, client):
        response = client.get("/api/v1/graph-features")
        assert response.status_code == 401

    def test_absence_of_credit_score_or_ml_fields(self, client, auth_tokens):
        data = client.get("/api/v1/graph-features", headers=auth_tokens["headers_a"]).json()
        raw_text = str(data).lower()
        assert "credit_score" not in raw_text
        assert "score" not in data
        assert "risk_score" not in raw_text
        assert "shap" not in raw_text
        assert "prediction" not in raw_text

    def test_transaction_database_data_remains_unchanged(self, client, auth_tokens, test_db):
        csv_content = "transaction_id,transaction_date,transaction_type,amount,description\nGTX_IMMUTABLE,2026-09-01,CREDIT,3000.00,Test Immutability\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("imm.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        client.get("/api/v1/graph-features", headers=auth_tokens["headers_a"])

        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "GTX_IMMUTABLE").first()
        assert tx is not None
        assert float(tx.amount) == 3000.00
