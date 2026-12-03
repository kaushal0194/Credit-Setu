"""
CreditSetu ML Model Training & Artifact Persistence – Phase 6
============================================================
Trains XGBoost (supervised prototype classifier) and Isolation Forest (anomaly detector)
using a deterministic prototype dataset derived from Phase 4 and Phase 5 feature schemas.

DISCLOSURE:
  The training dataset is synthetic prototype data generated for pipeline validation.
  It does NOT represent real-world credit bureau repayment outcomes or default data.
  Model outputs validate the engineering architecture only.

Artifacts Saved:
  - backend/ml/artifacts/xgboost_behavioral_v1.joblib
  - backend/ml/artifacts/isolation_forest_behavioral_v1.joblib
  - backend/ml/artifacts/model_metadata.json
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from datetime import datetime
from sklearn.ensemble import IsolationForest
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

MODEL_VERSION = "1.0"
FEATURE_SCHEMA_VERSION = "1.0"
RANDOM_SEED = 42

ARTIFACTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts")

FEATURE_NAMES = [
    # Income Stability (Phase 4)
    "total_income",
    "income_transaction_count",
    "average_income_per_transaction",
    "average_monthly_income",
    "income_frequency_per_month",
    "active_inflow_months",
    "zero_inflow_months",
    "income_coefficient_of_variation",

    # Expense Risk (Phase 4)
    "total_expense",
    "expense_transaction_count",
    "average_expense_per_transaction",
    "average_monthly_expense",
    "expense_to_income_ratio",
    "high_expense_period_ratio",
    "net_cash_flow",

    # Repayment Capacity Proxies (Phase 4)
    "average_balance",
    "minimum_balance",
    "ending_balance",
    "cash_buffer_ratio",

    # Business Growth Proxies (Phase 4)
    "inflow_growth_trend_proxy",
    "transaction_volume_trend_proxy",
    "net_cash_flow_trend_encoded",

    # Transaction Graph Features (Phase 5)
    "unique_counterparty_count",
    "incoming_counterparty_count",
    "outgoing_counterparty_count",
    "bi_directional_counterparty_count",
    "incoming_degree",
    "outgoing_degree",
    "raw_total_degree",
    "total_graph_amount",
    "total_incoming_amount",
    "total_outgoing_amount",
    "max_single_counterparty_volume",
]


def generate_prototype_dataset(n_samples: int = 300, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """
    Generates a deterministic synthetic prototype dataset for ML pipeline training.
    Simulates 300 distinct synthetic users (1 feature vector per user) to guarantee zero user-level leakage.
    """
    np.random.seed(seed)

    # Synthetic user IDs
    user_ids = [f"SYNTH_USER_{i+1:03d}" for i in range(n_samples)]

    # Simulate realistic financial feature distributions
    total_income = np.random.uniform(5000, 100000, n_samples)
    income_tx_count = np.random.randint(1, 30, n_samples)
    avg_income_per_tx = total_income / income_tx_count
    avg_monthly_income = total_income / 3.0
    income_freq_per_month = (income_tx_count / 90.0) * 30.0
    active_months = np.random.randint(1, 4, n_samples)
    zero_months = 3 - active_months
    income_cv = np.random.uniform(0.05, 1.5, n_samples)

    total_expense = total_income * np.random.uniform(0.2, 1.1, n_samples)
    expense_tx_count = np.random.randint(2, 40, n_samples)
    avg_expense_per_tx = total_expense / expense_tx_count
    avg_monthly_expense = total_expense / 3.0
    expense_to_income_ratio = total_expense / np.maximum(total_income, 1.0)
    high_expense_period_ratio = np.random.choice([0.0, 0.3333, 0.6667, 1.0], n_samples)
    net_cash_flow = total_income - total_expense

    avg_balance = np.random.uniform(1000, 50000, n_samples)
    min_balance = avg_balance * np.random.uniform(0.1, 0.8, n_samples)
    ending_balance = avg_balance * np.random.uniform(0.5, 1.5, n_samples)
    cash_buffer_ratio = avg_balance / np.maximum(avg_monthly_expense, 1.0)

    inflow_growth = np.random.uniform(-0.5, 1.5, n_samples)
    tx_vol_growth = np.random.uniform(-0.5, 1.5, n_samples)
    trend_encoded = np.random.choice([-1.0, 0.0, 1.0], n_samples)

    unique_cps = np.random.randint(1, 20, n_samples)
    incoming_cps = np.maximum(1, (unique_cps * np.random.uniform(0.4, 0.9, n_samples)).astype(int))
    outgoing_cps = np.maximum(1, (unique_cps * np.random.uniform(0.4, 0.9, n_samples)).astype(int))
    bi_dir_cps = np.minimum(incoming_cps, outgoing_cps) // 2

    inc_deg = incoming_cps
    out_deg = outgoing_cps
    raw_deg = inc_deg + out_deg

    tot_graph_amt = total_income + total_expense
    tot_inc_amt = total_income
    tot_out_amt = total_expense
    max_cp_vol = tot_graph_amt * np.random.uniform(0.2, 0.7, n_samples)

    data = {
        "user_id": user_ids,
        "total_income": total_income,
        "income_transaction_count": income_tx_count,
        "average_income_per_transaction": avg_income_per_tx,
        "average_monthly_income": avg_monthly_income,
        "income_frequency_per_month": income_freq_per_month,
        "active_inflow_months": active_months,
        "zero_inflow_months": zero_months,
        "income_coefficient_of_variation": income_cv,
        "total_expense": total_expense,
        "expense_transaction_count": expense_tx_count,
        "average_expense_per_transaction": avg_expense_per_tx,
        "average_monthly_expense": avg_monthly_expense,
        "expense_to_income_ratio": expense_to_income_ratio,
        "high_expense_period_ratio": high_expense_period_ratio,
        "net_cash_flow": net_cash_flow,
        "average_balance": avg_balance,
        "minimum_balance": min_balance,
        "ending_balance": ending_balance,
        "cash_buffer_ratio": cash_buffer_ratio,
        "inflow_growth_trend_proxy": inflow_growth,
        "transaction_volume_trend_proxy": tx_vol_growth,
        "net_cash_flow_trend_encoded": trend_encoded,
        "unique_counterparty_count": unique_cps,
        "incoming_counterparty_count": incoming_cps,
        "outgoing_counterparty_count": outgoing_cps,
        "bi_directional_counterparty_count": bi_dir_cps,
        "incoming_degree": inc_deg,
        "outgoing_degree": out_deg,
        "raw_total_degree": raw_deg,
        "total_graph_amount": tot_graph_amt,
        "total_incoming_amount": tot_inc_amt,
        "total_outgoing_amount": tot_out_amt,
        "max_single_counterparty_volume": max_cp_vol,
    }

    df = pd.DataFrame(data)

    # Synthetic binary target label: 1 if positive cash flow and healthy buffer, else 0
    # DISCLOSURE: Target rule uses input features directly; high metrics validate rule learning, not real credit risk.
    df["prototype_target_label"] = (
        (df["net_cash_flow"] > 0) & (df["expense_to_income_ratio"] < 0.85) & (df["cash_buffer_ratio"] > 1.0)
    ).astype(int)

    return df


def train_and_save_models():
    """
    Trains XGBoost and Isolation Forest models and saves artifacts.
    Enforces true 70% Train / 15% Validation / 15% Test partitioning across distinct synthetic users.
    """
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)

    df = generate_prototype_dataset(n_samples=300, seed=RANDOM_SEED)

    X = df[FEATURE_NAMES].fillna(0.0)
    y = df["prototype_target_label"]
    users = df["user_id"]

    # 1. First split: 70% train (210), 30% temp (90)
    X_train, X_temp, y_train, y_temp, u_train, u_temp = train_test_split(
        X, y, users, test_size=0.30, random_state=RANDOM_SEED, stratify=y
    )

    # 2. Second split: split 90 temp into 45 Validation (15%) and 45 Test (15%)
    X_val, X_test, y_val, y_test, u_val, u_test = train_test_split(
        X_temp, y_temp, u_temp, test_size=0.50, random_state=RANDOM_SEED, stratify=y_temp
    )

    # Verify zero user overlap across splits
    assert len(set(u_train).intersection(set(u_val))) == 0
    assert len(set(u_train).intersection(set(u_test))) == 0
    assert len(set(u_val).intersection(set(u_test))) == 0

    # 1. Train XGBoost Classifier
    xgb_model = XGBClassifier(
        n_estimators=50,
        max_depth=3,
        learning_rate=0.1,
        random_state=RANDOM_SEED,
        eval_metric="logloss",
    )
    xgb_model.fit(X_train, y_train)

    # Evaluate XGBoost on Validation Set
    y_val_pred = xgb_model.predict(X_val)
    y_val_prob = xgb_model.predict_proba(X_val)[:, 1]
    xgb_val_metrics = {
        "accuracy": round(float(accuracy_score(y_val, y_val_pred)), 4),
        "precision": round(float(precision_score(y_val, y_val_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_val, y_val_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_val, y_val_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_val, y_val_prob)), 4),
    }

    # Evaluate XGBoost on Independent Test Set
    y_test_pred = xgb_model.predict(X_test)
    y_test_prob = xgb_model.predict_proba(X_test)[:, 1]
    xgb_test_metrics = {
        "accuracy": round(float(accuracy_score(y_test, y_test_pred)), 4),
        "precision": round(float(precision_score(y_test, y_test_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_test_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, y_test_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_test_prob)), 4),
    }

    xgb_path = os.path.join(ARTIFACTS_DIR, "xgboost_behavioral_v1.joblib")
    joblib.dump(xgb_model, xgb_path)

    # 2. Train Isolation Forest Anomaly Detector
    iso_model = IsolationForest(
        n_estimators=100,
        contamination=0.1,
        random_state=RANDOM_SEED,
    )
    iso_model.fit(X_train)

    iso_test_preds = iso_model.predict(X_test)  # 1 for inlier, -1 for outlier/anomaly
    iso_test_scores = iso_model.decision_function(X_test)

    test_anomaly_count = int(np.sum(iso_test_preds == -1))
    iso_test_metrics = {
        "total_test_samples": len(X_test),
        "anomaly_count": test_anomaly_count,
        "anomaly_percentage": round((test_anomaly_count / len(X_test)) * 100.0, 2),
        "score_mean": round(float(np.mean(iso_test_scores)), 4),
        "score_min": round(float(np.min(iso_test_scores)), 4),
        "score_max": round(float(np.max(iso_test_scores)), 4),
    }

    iso_path = os.path.join(ARTIFACTS_DIR, "isolation_forest_behavioral_v1.joblib")
    joblib.dump(iso_model, iso_path)

    # Save Model Metadata JSON
    metadata = {
        "model_version": MODEL_VERSION,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "training_timestamp": datetime.utcnow().isoformat(),
        "random_seed": RANDOM_SEED,
        "feature_count": len(FEATURE_NAMES),
        "dataset_disclosure": (
            "DISCLOSURE: Synthetic prototype dataset generated for pipeline validation. "
            "It does NOT represent real-world credit outcomes or default data."
        ),
        "partition_sizes": {
            "train_samples": len(X_train),
            "train_user_count": len(u_train),
            "validation_samples": len(X_val),
            "validation_user_count": len(u_val),
            "test_samples": len(X_test),
            "test_user_count": len(u_test),
            "user_leakage_prevented": True,
        },
        "feature_names": FEATURE_NAMES,
        "xgboost_model": {
            "name": "xgboost_behavioral_v1",
            "artifact_file": "xgboost_behavioral_v1.joblib",
            "hyperparameters": {
                "n_estimators": 50,
                "max_depth": 3,
                "learning_rate": 0.1,
                "random_state": RANDOM_SEED,
                "eval_metric": "logloss",
            },
            "validation_metrics": xgb_val_metrics,
            "test_metrics": xgb_test_metrics,
        },
        "isolation_forest_model": {
            "name": "isolation_forest_behavioral_v1",
            "artifact_file": "isolation_forest_behavioral_v1.joblib",
            "hyperparameters": {
                "n_estimators": 100,
                "contamination": 0.1,
                "random_state": RANDOM_SEED,
            },
            "test_metrics": iso_test_metrics,
            "threshold_explanation": (
                "contamination=0.1 sets training decision boundary threshold tau. "
                "On unseen test set X_test, observed anomaly percentage reflects test sample distribution "
                "relative to fixed threshold tau."
            ),
        },
    }

    metadata_path = os.path.join(ARTIFACTS_DIR, "model_metadata.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata


if __name__ == "__main__":
    meta = train_and_save_models()
    print("Models successfully trained and artifacts saved!")
    print(json.dumps(meta, indent=2))

