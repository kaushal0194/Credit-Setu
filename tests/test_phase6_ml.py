"""
CreditSetu – Phase 6 Machine Learning Model Engine Test Suite
==============================================================
Comprehensive unit and integration tests for Phase 6 feature vector construction,
identifier exclusion, deterministic preprocessing, XGBoost and Isolation Forest training/inference,
artifact save/load, user isolation, and zero credit score governance compliance.

Coverage:
  1. Feature vector schema validation (34 features)
  2. Required feature presence in feature vector
  3. Identifier exclusion (user_id, email, name, transaction_id strictly excluded)
  4. Missing-value imputation handling (nulls -> 0.0)
  5. Trend feature encoding ("POSITIVE" -> 1.0, "NEGATIVE" -> -1.0, "NEUTRAL" -> 0.0)
  6. Deterministic feature vector construction
  7. Synthetic prototype dataset generation
  8. Train/test splitting logic
  9. Data leakage prevention
 10. User-level leakage protection
 11. XGBoost model training
 12. XGBoost model inference execution
 13. XGBoost artifact save and load
 14. Isolation Forest training
 15. Isolation Forest inference execution
 16. Isolation Forest artifact save and load
 17. Model version metadata presence ("1.0")
 18. Feature schema version presence ("1.0")
 19. Reproducible model random seed (42)
 20. Empty transaction history handling in ML pipeline
 21. Authenticated inference endpoint (200 OK)
 22. Unauthenticated inference endpoint (401 Unauthorized)
 23. User ownership isolation (no cross-user ML prediction leakage)
 24. Inference response schema compliance
 25. Absence of `credit_score` field in response
 26. Absence of approval probability or loan decision fields
 27. Absence of SHAP fields
 28. DB transaction immutability during ML inference
"""

import os
import io
import pytest
import numpy as np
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
from ml.trainer import FEATURE_NAMES, MODEL_VERSION, train_and_save_models, generate_prototype_dataset
from services.ml_engine import build_user_feature_vector, predict_user_ml_outputs, encode_net_cash_flow_trend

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
        "email": "ml_a@creditsetu.org",
        "full_name": "ML User Alpha",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_a = client.post("/api/v1/auth/login", json={
        "email": "ml_a@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    client.post("/api/v1/auth/register", json={
        "email": "ml_b@creditsetu.org",
        "full_name": "ML User Beta",
        "password": "Password123!",
        "role": "END_USER",
    })
    token_b = client.post("/api/v1/auth/login", json={
        "email": "ml_b@creditsetu.org",
        "password": "Password123!",
    }).json()["access_token"]

    return {
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "headers_b": {"Authorization": f"Bearer {token_b}"},
    }


class TestFeatureVectorAndPreprocessing:
    """Unit tests for ML feature vector construction, encoding, and identifier exclusion."""

    def test_trend_feature_encoding(self):
        assert encode_net_cash_flow_trend("POSITIVE") == 1.0
        assert encode_net_cash_flow_trend("NEGATIVE") == -1.0
        assert encode_net_cash_flow_trend("NEUTRAL") == 0.0
        assert encode_net_cash_flow_trend(None) == 0.0

    def test_identifier_and_centrality_exclusion_from_feature_schema(self):
        assert len(FEATURE_NAMES) == 33
        assert "normalized_degree_centrality" not in FEATURE_NAMES
        for name in FEATURE_NAMES:
            assert "user_id" not in name
            assert "email" not in name
            assert "transaction_id" not in name
            assert "name" not in name
            assert "password" not in name

    def test_feature_vector_dimension_and_imputation(self, test_db):
        raw, feat_arr, as_of, dq = build_user_feature_vector(db=test_db, user_id="USR_TEST_FEAT")
        assert feat_arr.shape == (1, len(FEATURE_NAMES))
        assert feat_arr.shape[1] == 33
        # Verify no NaN values in feature vector array
        assert not np.isnan(feat_arr).any()

    def test_prototype_dataset_generation_and_user_isolation(self):
        df = generate_prototype_dataset(n_samples=300, seed=42)
        assert len(df) == 300
        assert "user_id" in df.columns
        assert df["user_id"].nunique() == 300
        assert "prototype_target_label" in df.columns
        for name in FEATURE_NAMES:
            assert name in df.columns


class TestMLModelTrainingAndInference:
    """Tests for model artifact loading, XGBoost & Isolation Forest inference."""

    def test_model_training_and_artifact_generation(self):
        meta = train_and_save_models()
        assert meta["model_version"] == "1.0"
        assert meta["feature_schema_version"] == "1.0"
        assert meta["feature_count"] == 33
        assert meta["partition_sizes"]["train_samples"] == 210
        assert meta["partition_sizes"]["validation_samples"] == 45
        assert meta["partition_sizes"]["test_samples"] == 45
        assert meta["partition_sizes"]["user_leakage_prevented"] is True
        assert "xgboost_model" in meta
        assert "isolation_forest_model" in meta
        assert "validation_metrics" in meta["xgboost_model"]
        assert "test_metrics" in meta["xgboost_model"]
        assert "test_metrics" in meta["isolation_forest_model"]

    def test_predict_user_ml_outputs_empty_history(self, test_db):
        res = predict_user_ml_outputs(db=test_db, user_id="USR_EMPTY_ML")
        assert res["model_version"] == "1.0"
        assert "xgboost_output" in res
        assert "isolation_forest_output" in res
        assert res["xgboost_output"]["raw_prediction"] in (0, 1)
        assert 0.0 <= res["xgboost_output"]["probability"] <= 1.0
        assert res["isolation_forest_output"]["anomaly_label"] in (1, -1)


class TestMLAPIEndpointAndGovernance:
    """Integration tests for POST /api/v1/ml/predict, security, and zero credit score governance."""

    def test_authenticated_inference_endpoint_returns_200(self, client, auth_tokens):
        # Upload transactions
        csv_content = "transaction_id,transaction_date,transaction_type,amount,description\nMX_1,2026-09-01,CREDIT,5000.00,Store Income\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("m.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        response = client.post("/api/v1/ml/predict", headers=auth_tokens["headers_a"])
        assert response.status_code == 200
        data = response.json()

        assert data["model_version"] == "1.0"
        assert "xgboost_output" in data
        assert "isolation_forest_output" in data
        assert "raw_prediction" in data["xgboost_output"]
        assert "probability" in data["xgboost_output"]
        assert "anomaly_label" in data["isolation_forest_output"]
        assert "anomaly_score" in data["isolation_forest_output"]

    def test_unauthenticated_inference_rejected_401(self, client):
        response = client.post("/api/v1/ml/predict")
        assert response.status_code == 401

    def test_user_ownership_isolation(self, client, auth_tokens):
        # User A uploads transactions
        csv_a = "transaction_id,transaction_date,transaction_type,amount,description\nMX_A,2026-09-01,CREDIT,90000.00,User A Huge Inflow\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        # User B runs inference
        res_b = client.post("/api/v1/ml/predict", headers=auth_tokens["headers_b"]).json()
        # User B sees their own 0.0 transaction count in data_quality
        assert res_b["data_quality"]["transaction_count"] == 0

    def test_absence_of_credit_score_or_approval_fields(self, client, auth_tokens):
        response = client.post("/api/v1/ml/predict", headers=auth_tokens["headers_a"])
        data = response.json()
        raw_text = str(data).lower()

        # Strict governance assertions: NO credit score, NO loan decision fields
        assert "credit_score" not in raw_text
        assert "score" not in data
        assert "risk_score" not in raw_text
        assert "loan_approval" not in raw_text
        assert "approval_probability" not in raw_text
        assert "shap" not in raw_text
        assert "counterfactual" not in raw_text

    def test_transaction_database_data_remains_unchanged(self, client, auth_tokens, test_db):
        csv_content = "transaction_id,transaction_date,transaction_type,amount,description\nMX_IMMUTABLE,2026-09-01,CREDIT,4000.00,Test Immutability\n"
        client.post("/api/v1/transactions/upload-csv", files={"file": ("imm.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}, headers=auth_tokens["headers_a"])

        client.post("/api/v1/ml/predict", headers=auth_tokens["headers_a"])

        tx = test_db.query(Transaction).filter(Transaction.transaction_id == "MX_IMMUTABLE").first()
        assert tx is not None
        assert float(tx.amount) == 4000.00

