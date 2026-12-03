"""
CreditSetu Explainability & Counterfactual Engine – Phase 8
============================================================
Provides deterministic SHAP explanations for Phase 6 ML outputs
and counterfactual sensitivity analysis for the Phase 7 Credit Health Score.

Score & ML Governance Rules:
  - SHAP explains Phase 6 XGBoost model outputs ONLY.
  - SHAP does NOT determine or alter the Phase 7 Credit Health Score (0-100).
  - Counterfactual analysis calculates hypothetical score improvements by passing
    bounded feature modifications through the existing Phase 7 score engine.
  - Counterfactuals operate on copies of feature vectors; stored transaction data is NEVER mutated.
  - All outputs include prototype disclaimers and avoid causal real-world claims.

Versions:
  Explainability Engine Version: 1.0
  Counterfactual Engine Version: 1.0
"""

import copy
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
import shap
from sqlalchemy.orm import Session

from services.feature_engineering import extract_user_features
from services.ml_engine import (
    build_user_feature_vector,
    load_model_artifacts,
)
from services.score_engine import (
    calculate_credit_health_score,
    compute_income_stability_pillar,
    compute_expense_risk_pillar,
    compute_repayment_capacity_pillar,
    compute_business_growth_pillar,
    WEIGHT_INCOME_STABILITY,
    WEIGHT_EXPENSE_RISK,
    WEIGHT_REPAYMENT_CAPACITY,
    WEIGHT_BUSINESS_GROWTH,
    SCORE_ENGINE_VERSION,
    _clip,
)
from ml.trainer import FEATURE_NAMES, MODEL_VERSION, FEATURE_SCHEMA_VERSION

EXPLAINABILITY_ENGINE_VERSION = "1.0"
COUNTERFACTUAL_ENGINE_VERSION = "1.0"

SHAP_DISCLOSURE = (
    "SHAP explains the Phase 6 prototype model output. "
    "It does not alter or mathematically determine the Phase 7 Credit Health Score."
)

COUNTERFACTUAL_DISCLOSURE = (
    "Counterfactual results show how the current prototype scoring formula responds "
    "to hypothetical feature changes. They are not lending recommendations or approval predictions."
)

SYNTHETIC_DATA_DISCLOSURE = (
    "DISCLOSURE: Synthetic prototype model explanations and counterfactual sensitivity analysis. "
    "They describe prototype model behavior and mathematical formula sensitivity only, "
    "and do NOT establish real-world causal importance or guarantee real-world lending outcomes."
)

_shap_explainer_cache = None


def get_shap_explainer():
    """Lazily initializes and caches the SHAP TreeExplainer for the Phase 6 XGBoost model."""
    global _shap_explainer_cache
    if _shap_explainer_cache is None:
        xgb_model, _, _ = load_model_artifacts()
        _shap_explainer_cache = shap.TreeExplainer(xgb_model)
    return _shap_explainer_cache


def generate_shap_explanation(
    db: Session,
    user_id: str,
    as_of_date_str: Optional[str] = None,
) -> Dict:
    """
    Computes deterministic SHAP contributions for the authenticated user's Phase 6 XGBoost prediction.

    Returns structured output containing:
      - model metadata & versions
      - XGBoost raw prediction & probability
      - baseline value (expected value)
      - ranked feature contributions (top positive, top negative, all ranked by absolute magnitude)
      - direction of each feature contribution
      - explicit governance & synthetic data disclosures
    """
    xgb_model, _, meta = load_model_artifacts()
    explainer = get_shap_explainer()

    raw_features, feature_array, as_of_date, data_quality = build_user_feature_vector(
        db=db, user_id=user_id, as_of_date_str=as_of_date_str
    )

    df_features = pd.DataFrame(feature_array, columns=FEATURE_NAMES)

    # 1. Model Inference
    xgb_raw_pred = int(xgb_model.predict(df_features)[0])
    xgb_probs = xgb_model.predict_proba(df_features)[0]
    xgb_prob_positive = round(float(xgb_probs[1]), 4)

    # 2. SHAP Explanation
    explanation = explainer(df_features)
    shap_vals = explanation.values[0]  # array of 33 floats
    base_val = float(explanation.base_values[0]) if hasattr(explanation.base_values, '__len__') else float(explanation.base_values)

    all_contributions = []
    for idx, feat_name in enumerate(FEATURE_NAMES):
        s_val = round(float(shap_vals[idx]), 6)
        f_val = float(raw_features[feat_name])

        if s_val > 0.0001:
            direction = "positive"
            explanation_text = "Contributed positively to the model output probability."
        elif s_val < -0.0001:
            direction = "negative"
            explanation_text = "Contributed negatively to the model output probability."
        else:
            direction = "neutral"
            explanation_text = "Had neutral/zero contribution to the model output probability."

        all_contributions.append({
            "feature_name": feat_name,
            "feature_value": f_val,
            "shap_value": s_val,
            "direction": direction,
            "explanation": explanation_text,
        })

    # Sort contributions
    pos_contribs = sorted(
        [c for c in all_contributions if c["direction"] == "positive"],
        key=lambda x: x["shap_value"],
        reverse=True,
    )
    neg_contribs = sorted(
        [c for c in all_contributions if c["direction"] == "negative"],
        key=lambda x: x["shap_value"],
    )
    abs_ranked = sorted(
        all_contributions,
        key=lambda x: abs(x["shap_value"]),
        reverse=True,
    )

    return {
        "explainability_engine_version": EXPLAINABILITY_ENGINE_VERSION,
        "model_version": MODEL_VERSION,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "user_id": user_id,
        "as_of_date": as_of_date,
        "model_name": "xgboost_behavioral_v1",
        "raw_prediction": xgb_raw_pred,
        "positive_class_probability": xgb_prob_positive,
        "base_value": round(base_val, 6),
        "data_quality": data_quality,
        "top_positive_contributors": pos_contribs[:5],
        "top_negative_contributors": neg_contribs[:5],
        "ranked_contributions": abs_ranked,
        "shap_disclosure": SHAP_DISCLOSURE,
        "dataset_disclosure": SYNTHETIC_DATA_DISCLOSURE,
    }


def generate_counterfactual_analysis(
    db: Session,
    user_id: str,
    as_of_date_str: Optional[str] = None,
) -> Dict:
    """
    Generates actionable counterfactual suggestions showing how specific financial feature
    changes alter the calculated Phase 7 Credit Health Score under existing deterministic formulas.

    Methodology:
      - Uses bounded deterministic single-feature target perturbation (evaluates fixed candidate targets).
      - True continuous minimum-distance optimization is NOT implemented.

    Guarantees:
      - Operates on copies of extracted Phase 4 features (no database mutations).
      - Uses existing Phase 7 score engine pillar formulas.
      - Enforces valid feature range safety constraints.
      - Respects minimum history rule (returns INSUFFICIENT_DATA if transaction_count < 3).
    """
    # 1. Baseline Phase 7 Score
    baseline = calculate_credit_health_score(db=db, user_id=user_id, as_of_date_str=as_of_date_str)
    dq = baseline.get("data_quality", {})
    as_of_date = baseline.get("as_of_date")

    if dq.get("status") == "INSUFFICIENT_DATA" or baseline["credit_health_score"] is None:
        return {
            "counterfactual_engine_version": COUNTERFACTUAL_ENGINE_VERSION,
            "score_engine_version": SCORE_ENGINE_VERSION,
            "user_id": user_id,
            "as_of_date": as_of_date,
            "baseline_score": None,
            "data_quality": dq,
            "status": "INSUFFICIENT_DATA",
            "counterfactuals": [],
            "counterfactual_disclosure": COUNTERFACTUAL_DISCLOSURE,
            "dataset_disclosure": SYNTHETIC_DATA_DISCLOSURE,
        }

    baseline_score = float(baseline["credit_health_score"])

    # 2. Extract Phase 4 baseline features
    p4_baseline = extract_user_features(db=db, user_id=user_id, as_of_date_str=as_of_date_str)

    p4_inc_base = copy.deepcopy(p4_baseline.get("income_stability", {}))
    p4_exp_base = copy.deepcopy(p4_baseline.get("expense_risk", {}))
    p4_rep_base = copy.deepcopy(p4_baseline.get("repayment_capacity", {}))
    p4_gro_base = copy.deepcopy(p4_baseline.get("business_growth", {}))

    counterfactual_candidates = []

    # -----------------------------------------------------------------------
    # Candidate Generation — Bounded Single-Feature Modifications
    # -----------------------------------------------------------------------

    # Candidate 1: Reduce Expense-to-Income Ratio
    curr_eti = p4_exp_base.get("expense_to_income_ratio")
    if curr_eti is not None and curr_eti > 0.40:
        target_eti = round(max(0.30, curr_eti - 0.20), 2)
        if target_eti < curr_eti:
            p4_exp_mod = copy.deepcopy(p4_exp_base)
            p4_exp_mod["expense_to_income_ratio"] = target_eti

            s_inc = compute_income_stability_pillar(p4_inc_base)
            s_exp = compute_expense_risk_pillar(p4_exp_mod)
            s_rep = compute_repayment_capacity_pillar(p4_rep_base, p4_exp_mod)
            s_gro = compute_business_growth_pillar(p4_gro_base)

            new_score = round(_clip(
                WEIGHT_INCOME_STABILITY * s_inc +
                WEIGHT_EXPENSE_RISK * s_exp +
                WEIGHT_REPAYMENT_CAPACITY * s_rep +
                WEIGHT_BUSINESS_GROWTH * s_gro
            , 0.0, 100.0), 1)

            delta = round(new_score - baseline_score, 1)
            if delta > 0:
                counterfactual_candidates.append({
                    "changed_feature": "expense_to_income_ratio",
                    "original_value": float(curr_eti),
                    "proposed_value": float(target_eti),
                    "absolute_change": round(float(target_eti - curr_eti), 2),
                    "percentage_change": round(float((target_eti - curr_eti) / curr_eti) * 100.0, 1),
                    "affected_pillars": ["expense_risk"],
                    "counterfactual_score": new_score,
                    "score_improvement": delta,
                    "actionable_suggestion": (
                        f"Reducing the expense-to-income ratio from {curr_eti:.2f} to {target_eti:.2f} "
                        f"would increase the Expense Risk pillar and improve the calculated Credit Health Score by +{delta:.1f} points."
                    ),
                    "constraint_status": "VALID_BOUNDED_CHANGE",
                })

    # Candidate 2: Increase Cash Buffer Ratio
    curr_buffer = p4_rep_base.get("cash_buffer_ratio")
    curr_buf_val = 0.0 if curr_buffer is None else float(curr_buffer)
    if curr_buf_val < 2.0:
        target_buffer = round(min(2.0, curr_buf_val + 0.75), 2)
        if target_buffer > curr_buf_val:
            p4_rep_mod = copy.deepcopy(p4_rep_base)
            p4_rep_mod["cash_buffer_ratio"] = target_buffer

            s_inc = compute_income_stability_pillar(p4_inc_base)
            s_exp = compute_expense_risk_pillar(p4_exp_base)
            s_rep = compute_repayment_capacity_pillar(p4_rep_mod, p4_exp_base)
            s_gro = compute_business_growth_pillar(p4_gro_base)

            new_score = round(_clip(
                WEIGHT_INCOME_STABILITY * s_inc +
                WEIGHT_EXPENSE_RISK * s_exp +
                WEIGHT_REPAYMENT_CAPACITY * s_rep +
                WEIGHT_BUSINESS_GROWTH * s_gro
            , 0.0, 100.0), 1)

            delta = round(new_score - baseline_score, 1)
            if delta > 0:
                pct_chg = round(((target_buffer - curr_buf_val) / curr_buf_val) * 100.0, 1) if curr_buf_val > 0 else None
                counterfactual_candidates.append({
                    "changed_feature": "cash_buffer_ratio",
                    "original_value": float(curr_buf_val),
                    "proposed_value": float(target_buffer),
                    "absolute_change": round(float(target_buffer - curr_buf_val), 2),
                    "percentage_change": pct_chg,
                    "affected_pillars": ["repayment_capacity"],
                    "counterfactual_score": new_score,
                    "score_improvement": delta,
                    "actionable_suggestion": (
                        f"Increasing the cash buffer ratio from {curr_buf_val:.2f} to {target_buffer:.2f} "
                        f"would increase the Repayment Capacity pillar and improve the calculated Credit Health Score by +{delta:.1f} points."
                    ),
                    "constraint_status": "VALID_BOUNDED_CHANGE",
                })

    # Candidate 3: Improve Income Consistency (Reduce Coefficient of Variation)
    curr_cv = p4_inc_base.get("income_coefficient_of_variation")
    if curr_cv is not None and float(curr_cv) > 0.10:
        curr_cv_val = float(curr_cv)
        target_cv = round(max(0.05, curr_cv_val - 0.30), 2)
        if target_cv < curr_cv_val:
            p4_inc_mod = copy.deepcopy(p4_inc_base)
            p4_inc_mod["income_coefficient_of_variation"] = target_cv

            s_inc = compute_income_stability_pillar(p4_inc_mod)
            s_exp = compute_expense_risk_pillar(p4_exp_base)
            s_rep = compute_repayment_capacity_pillar(p4_rep_base, p4_exp_base)
            s_gro = compute_business_growth_pillar(p4_gro_base)

            new_score = round(_clip(
                WEIGHT_INCOME_STABILITY * s_inc +
                WEIGHT_EXPENSE_RISK * s_exp +
                WEIGHT_REPAYMENT_CAPACITY * s_rep +
                WEIGHT_BUSINESS_GROWTH * s_gro
            , 0.0, 100.0), 1)

            delta = round(new_score - baseline_score, 1)
            if delta > 0:
                pct_chg = round(((target_cv - curr_cv_val) / curr_cv_val) * 100.0, 1)
                counterfactual_candidates.append({
                    "changed_feature": "income_coefficient_of_variation",
                    "original_value": float(curr_cv_val),
                    "proposed_value": float(target_cv),
                    "absolute_change": round(float(target_cv - curr_cv_val), 2),
                    "percentage_change": pct_chg,
                    "affected_pillars": ["income_stability"],
                    "counterfactual_score": new_score,
                    "score_improvement": delta,
                    "actionable_suggestion": (
                        f"Improving income consistency (lowering monthly income variance CV from {curr_cv_val:.2f} to {target_cv:.2f}) "
                        f"would increase the Income Stability pillar and improve the calculated Credit Health Score by +{delta:.1f} points."
                    ),
                    "constraint_status": "VALID_BOUNDED_CHANGE",
                })

    # Candidate 4: Active Inflow Months
    curr_active = p4_inc_base.get("active_inflow_months", 0)
    if curr_active < 3:
        target_active = 3
        p4_inc_mod = copy.deepcopy(p4_inc_base)
        p4_inc_mod["active_inflow_months"] = target_active

        s_inc = compute_income_stability_pillar(p4_inc_mod)
        s_exp = compute_expense_risk_pillar(p4_exp_base)
        s_rep = compute_repayment_capacity_pillar(p4_rep_base, p4_exp_base)
        s_gro = compute_business_growth_pillar(p4_gro_base)

        new_score = round(_clip(
            WEIGHT_INCOME_STABILITY * s_inc +
            WEIGHT_EXPENSE_RISK * s_exp +
            WEIGHT_REPAYMENT_CAPACITY * s_rep +
            WEIGHT_BUSINESS_GROWTH * s_gro
        , 0.0, 100.0), 1)

        delta = round(new_score - baseline_score, 1)
        if delta > 0:
            counterfactual_candidates.append({
                "changed_feature": "active_inflow_months",
                "original_value": float(curr_active),
                "proposed_value": float(target_active),
                "absolute_change": float(target_active - curr_active),
                "percentage_change": round(((target_active - curr_active) / curr_active) * 100.0, 1) if curr_active > 0 else None,
                "affected_pillars": ["income_stability"],
                "counterfactual_score": new_score,
                "score_improvement": delta,
                "actionable_suggestion": (
                    f"Maintaining active inflows across all 3 months (from {curr_active} to {target_active} active months) "
                    f"would increase the Income Stability pillar and improve the calculated Credit Health Score by +{delta:.1f} points."
                ),
                "constraint_status": "VALID_BOUNDED_CHANGE",
            })

    # Candidate 5: Net Cash Flow Trend (Business Growth)
    curr_ncf_trend = str(p4_gro_base.get("net_cash_flow_trend", "NEUTRAL")).upper()
    if curr_ncf_trend != "POSITIVE":
        target_trend = "POSITIVE"
        p4_gro_mod = copy.deepcopy(p4_gro_base)
        p4_gro_mod["net_cash_flow_trend"] = target_trend

        s_inc = compute_income_stability_pillar(p4_inc_base)
        s_exp = compute_expense_risk_pillar(p4_exp_base)
        s_rep = compute_repayment_capacity_pillar(p4_rep_base, p4_exp_base)
        s_gro = compute_business_growth_pillar(p4_gro_mod)

        new_score = round(_clip(
            WEIGHT_INCOME_STABILITY * s_inc +
            WEIGHT_EXPENSE_RISK * s_exp +
            WEIGHT_REPAYMENT_CAPACITY * s_rep +
            WEIGHT_BUSINESS_GROWTH * s_gro
        , 0.0, 100.0), 1)

        delta = round(new_score - baseline_score, 1)
        if delta > 0:
            counterfactual_candidates.append({
                "changed_feature": "net_cash_flow_trend",
                "original_value": curr_ncf_trend,
                "proposed_value": target_trend,
                "absolute_change": None,
                "percentage_change": None,
                "affected_pillars": ["business_growth"],
                "counterfactual_score": new_score,
                "score_improvement": delta,
                "actionable_suggestion": (
                    f"Transitioning net cash flow trend from {curr_ncf_trend} to POSITIVE "
                    f"would increase the Business Growth pillar and improve the calculated Credit Health Score by +{delta:.1f} points."
                ),
                "constraint_status": "VALID_BOUNDED_CHANGE",
            })

    # Sort counterfactuals by score_improvement descending
    sorted_counterfactuals = sorted(counterfactual_candidates, key=lambda x: x["score_improvement"], reverse=True)

    return {
        "counterfactual_engine_version": COUNTERFACTUAL_ENGINE_VERSION,
        "score_engine_version": SCORE_ENGINE_VERSION,
        "user_id": user_id,
        "as_of_date": as_of_date,
        "baseline_score": baseline_score,
        "data_quality": dq,
        "status": "SUFFICIENT",
        "counterfactuals": sorted_counterfactuals,
        "counterfactual_disclosure": COUNTERFACTUAL_DISCLOSURE,
        "dataset_disclosure": SYNTHETIC_DATA_DISCLOSURE,
    }
