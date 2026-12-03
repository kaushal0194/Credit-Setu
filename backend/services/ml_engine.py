"""
CreditSetu Machine Learning Inference Service – Phase 6
======================================================
Deterministic ML inference service combining Phase 4 behavioral features and Phase 5 graph features.
Runs XGBoost (prototype classifier) and Isolation Forest (anomaly detector) inference.

Model Output Only – Strictly NO Credit Score (0-100) or Loan Approval Decisions.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from services.feature_engineering import extract_user_features
from services.graph_engine import extract_transaction_graph
from ml.trainer import FEATURE_NAMES, ARTIFACTS_DIR, MODEL_VERSION, FEATURE_SCHEMA_VERSION


def encode_net_cash_flow_trend(trend_str: Optional[str]) -> float:
    """Encodes categorical net cash flow trend to float numeric value."""
    if not trend_str:
        return 0.0
    upper = trend_str.upper()
    if upper == "POSITIVE":
        return 1.0
    elif upper == "NEGATIVE":
        return -1.0
    return 0.0


def build_user_feature_vector(
    db: Session,
    user_id: str,
    as_of_date_str: Optional[str] = None,
) -> Tuple[Dict, np.ndarray, str, Dict]:
    """
    Extracts Phase 4 and Phase 5 features, applies missing value imputation & trend encoding,
    and returns feature vector dictionary & numpy array strictly ordered by FEATURE_NAMES.
    Excludes identifier columns (user_id, email, transaction_id, etc.).
    """
    p4_data = extract_user_features(db=db, user_id=user_id, as_of_date_str=as_of_date_str)
    p5_data = extract_transaction_graph(db=db, user_id=user_id, as_of_date_str=as_of_date_str)

    inc = p4_data["income_stability"]
    exp = p4_data["expense_risk"]
    rep = p4_data["repayment_capacity"]
    gro = p4_data["business_growth"]

    cp = p5_data["counterparty_features"]
    deg = p5_data["degree_features"]
    rel = p5_data["transaction_relationship_features"]

    trend_val = encode_net_cash_flow_trend(gro.get("net_cash_flow_trend"))

    raw_features = {
        # Income Stability
        "total_income": float(inc.get("total_income", 0.0)),
        "income_transaction_count": float(inc.get("income_transaction_count", 0)),
        "average_income_per_transaction": float(inc.get("average_income_per_transaction") or 0.0),
        "average_monthly_income": float(inc.get("average_monthly_income", 0.0)),
        "income_frequency_per_month": float(inc.get("income_frequency_per_month", 0.0)),
        "active_inflow_months": float(inc.get("active_inflow_months", 0)),
        "zero_inflow_months": float(inc.get("zero_inflow_months", 0)),
        "income_coefficient_of_variation": float(inc.get("income_coefficient_of_variation") or 0.0),

        # Expense Risk
        "total_expense": float(exp.get("total_expense", 0.0)),
        "expense_transaction_count": float(exp.get("expense_transaction_count", 0)),
        "average_expense_per_transaction": float(exp.get("average_expense_per_transaction") or 0.0),
        "average_monthly_expense": float(exp.get("average_monthly_expense", 0.0)),
        "expense_to_income_ratio": float(exp.get("expense_to_income_ratio") or 0.0),
        "high_expense_period_ratio": float(exp.get("high_expense_period_ratio", 0.0)),
        "net_cash_flow": float(exp.get("net_cash_flow", 0.0)),

        # Repayment Capacity
        "average_balance": float(rep.get("average_balance") or 0.0),
        "minimum_balance": float(rep.get("minimum_balance") or 0.0),
        "ending_balance": float(rep.get("ending_balance") or 0.0),
        "cash_buffer_ratio": float(rep.get("cash_buffer_ratio") or 0.0),

        # Business Growth
        "inflow_growth_trend_proxy": float(gro.get("inflow_growth_trend_proxy") or 0.0),
        "transaction_volume_trend_proxy": float(gro.get("transaction_volume_trend_proxy") or 0.0),
        "net_cash_flow_trend_encoded": trend_val,

        # Transaction Graph
        "unique_counterparty_count": float(cp.get("unique_counterparty_count", 0)),
        "incoming_counterparty_count": float(cp.get("incoming_counterparty_count", 0)),
        "outgoing_counterparty_count": float(cp.get("outgoing_counterparty_count", 0)),
        "bi_directional_counterparty_count": float(cp.get("bi_directional_counterparty_count", 0)),
        "incoming_degree": float(deg.get("incoming_degree", 0)),
        "outgoing_degree": float(deg.get("outgoing_degree", 0)),
        "raw_total_degree": float(deg.get("raw_total_degree", 0)),
        "total_graph_amount": float(rel.get("total_graph_amount", 0.0)),
        "total_incoming_amount": float(rel.get("total_incoming_amount", 0.0)),
        "total_outgoing_amount": float(rel.get("total_outgoing_amount", 0.0)),
        "max_single_counterparty_volume": float(rel.get("max_single_counterparty_volume", 0.0)),
    }

    feature_array = np.array([[raw_features[name] for name in FEATURE_NAMES]], dtype=np.float32)

    return raw_features, feature_array, p4_data["as_of_date"], p4_data["data_quality"]


_xgb_cache = None
_iso_cache = None
_meta_cache = None


def load_model_artifacts():
    """Loads saved model artifacts from ARTIFACTS_DIR."""
    global _xgb_cache, _iso_cache, _meta_cache

    if _xgb_cache is None or _iso_cache is None:
        xgb_path = os.path.join(ARTIFACTS_DIR, "xgboost_behavioral_v1.joblib")
        iso_path = os.path.join(ARTIFACTS_DIR, "isolation_forest_behavioral_v1.joblib")
        meta_path = os.path.join(ARTIFACTS_DIR, "model_metadata.json")

        if not os.path.exists(xgb_path) or not os.path.exists(iso_path):
            from ml.trainer import train_and_save_models
            train_and_save_models()

        _xgb_cache = joblib.load(xgb_path)
        _iso_cache = joblib.load(iso_path)

        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                _meta_cache = json.load(f)
        else:
            _meta_cache = {}

    return _xgb_cache, _iso_cache, _meta_cache


def predict_user_ml_outputs(
    db: Session,
    user_id: str,
    as_of_date_str: Optional[str] = None,
) -> Dict:
    """
    Executes model inference for authenticated user.
    Returns structured model output dictionary containing XGBoost and Isolation Forest outputs ONLY.
    """
    xgb_model, iso_model, meta = load_model_artifacts()

    raw_features, feature_array, as_of_date, data_quality = build_user_feature_vector(
        db=db, user_id=user_id, as_of_date_str=as_of_date_str
    )

    df_features = pd.DataFrame(feature_array, columns=FEATURE_NAMES)

    # 1. XGBoost Inference
    xgb_raw_pred = int(xgb_model.predict(df_features)[0])
    xgb_probs = xgb_model.predict_proba(df_features)[0]
    xgb_prob_positive = round(float(xgb_probs[1]), 4)

    # 2. Isolation Forest Inference
    iso_label = int(iso_model.predict(df_features)[0])  # 1 = inlier (normal), -1 = outlier (anomaly)
    iso_score = round(float(iso_model.decision_function(df_features)[0]), 4)

    return {
        "model_version": MODEL_VERSION,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "user_id": user_id,
        "as_of_date": as_of_date,
        "dataset_disclosure": (
            "DISCLOSURE: Synthetic prototype model outputs. "
            "Model outputs validate engineering architecture only and do NOT represent real-world credit predictions."
        ),
        "data_quality": data_quality,
        "xgboost_output": {
            "model_name": "xgboost_behavioral_v1",
            "raw_prediction": xgb_raw_pred,
            "probability": xgb_prob_positive,
        },
        "isolation_forest_output": {
            "model_name": "isolation_forest_behavioral_v1",
            "anomaly_label": iso_label,
            "anomaly_score": iso_score,
            "is_anomaly": bool(iso_label == -1),
        },
    }
