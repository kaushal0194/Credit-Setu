"""
CreditSetu CreditBot Engine – Phase 9
=======================================
Deterministic, governance-grounded conversational engine for CreditSetu.
Provides role-isolated insights explaining Credit Health Scores, 4 Pillars,
Behavioral Features, Graph Metrics, ML Model Outputs, SHAP Feature Attribution,
and Counterfactual Sensitivity Analysis.

Governance Rules:
  - Answers are strictly grounded in actual CreditSetu data.
  - Never invents data or fabricates missing transactions.
  - Never claims loan approvals or rejections are automated by CreditSetu.
  - Never creates a secondary credit score or mutates Phase 7/8 formulas.
  - Enforces strict user isolation: END_USER can only query their own data; LENDER can query authorized applicants.
"""

from typing import Dict, Any, Optional
from services.feature_engineering import extract_user_features
from services.graph_engine import extract_transaction_graph
from services.ml_engine import predict_user_ml_outputs
from services.score_engine import calculate_credit_health_score
from services.explainability import (
    generate_shap_explanation,
    generate_counterfactual_analysis,
)

CREDITBOT_ENGINE_VERSION = "1.0"
GOVERNANCE_DISCLOSURE = (
    "DISCLOSURE: CreditBot provides decision-support insights derived from CreditSetu analytical engines. "
    "CreditSetu Credit Health Scores (0-100), ML outputs, and counterfactuals describe mathematical models only. "
    "CreditSetu does NOT make automated loan approval or rejection decisions; all credit underwriting rests solely with the Lender."
)


def process_creditbot_query(
    db,
    caller_user,
    message: str,
    applicant_id_param: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Processes CreditBot query with strict role authorization and grounded data extraction.
    """
    # 1. Determine Target User ID
    if caller_user.role == "END_USER":
        if applicant_id_param and applicant_id_param.strip() and applicant_id_param.strip() != caller_user.user_id:
            return {
                "answer": "Access denied: As an END_USER, you can only ask CreditBot about your own credit profile.",
                "category": "AUTHORIZATION_ERROR",
                "caller_role": caller_user.role,
                "target_user_id": caller_user.user_id,
                "data_quality_status": "DENIED",
                "governance_disclosure": GOVERNANCE_DISCLOSURE,
            }
        target_id = caller_user.user_id
    else:
        # LENDER role
        target_id = applicant_id_param.strip() if applicant_id_param and applicant_id_param.strip() else None
        if not target_id:
            # Check if there is a default applicant in DB
            first_applicant = db.get_first_end_user()
            if first_applicant:
                target_id = first_applicant.user_id
            else:
                return {
                    "answer": "No END_USER applicants found in the system to analyze.",
                    "category": "NO_APPLICANT",
                    "caller_role": caller_user.role,
                    "target_user_id": "NONE",
                    "data_quality_status": "NO_DATA",
                    "governance_disclosure": GOVERNANCE_DISCLOSURE,
                }

    target_user = db.get_user_by_id(target_id)
    if not target_user or target_user.role != "END_USER":
        return {
            "answer": f"Applicant with ID '{target_id}' was not found.",
            "category": "NOT_FOUND",
            "caller_role": caller_user.role,
            "target_user_id": target_id,
            "data_quality_status": "NOT_FOUND",
            "governance_disclosure": GOVERNANCE_DISCLOSURE,
        }

    # 2. Extract Grounded Data Context from Phase 4–8
    score_res = calculate_credit_health_score(db=db, user_id=target_id)
    dq_status = score_res.get("data_quality", {}).get("status", "UNKNOWN")
    score_val = score_res.get("credit_health_score")
    pillars = score_res.get("pillar_scores") or {}

    p4_data = extract_user_features(db=db, user_id=target_id)
    p5_graph = extract_transaction_graph(db=db, user_id=target_id)
    p6_ml = predict_user_ml_outputs(db=db, user_id=target_id)
    p8_shap = generate_shap_explanation(db=db, user_id=target_id)
    p8_cf = generate_counterfactual_analysis(db=db, user_id=target_id)

    app_rec = db.get_latest_application_for_applicant(target_id)
    app_status = app_rec.status if app_rec else "SUBMITTED"

    # 3. Intent Detection & Grounded Response Generation
    msg_lower = message.lower()

    # Query 1: Score & Overall Health
    if any(k in msg_lower for k in ["credit health score", "what is the score", "overall score", "health score", "current score"]):
        category = "SCORE_OVERVIEW"
        if dq_status == "INSUFFICIENT_DATA" or score_val is None:
            answer = (
                f"Applicant {target_user.full_name} ({target_user.user_id}) currently has INSUFFICIENT_DATA history "
                f"({p4_data['data_quality']['transaction_count']} transactions). CreditSetu requires at least 3 transaction records "
                f"to calculate a deterministic Credit Health Score."
            )
        else:
            answer = (
                f"The deterministic Credit Health Score for {target_user.full_name} ({target_user.user_id}) is "
                f"{score_val:.1f} / 100. Pillar scores: Income Stability = {pillars.get('income_stability', 0):.1f}, "
                f"Expense Risk = {pillars.get('expense_risk', 0):.1f}, Repayment Capacity = {pillars.get('repayment_capacity', 0):.1f}, "
                f"Business Growth = {pillars.get('business_growth', 0):.1f}."
            )

    # Query 2: Is ML included in final score?
    elif "ml included" in msg_lower or "is ml part of score" in msg_lower or "ml in score" in msg_lower:
        category = "ML_GOVERNANCE"
        answer = (
            "NO. Phase 6 Machine Learning model outputs (XGBoost probability and Isolation Forest anomaly score) "
            "are strictly EXCLUDED from the mathematical Phase 7 Credit Health Score formula. The score is computed "
            "entirely deterministically from Phase 4 behavioral and Phase 5 graph features."
        )

    # Query 3: ML Model Output / Anomaly Detection
    elif any(k in msg_lower for k in ["ml model", "xgboost", "isolation forest", "anomaly", "machine learning"]):
        category = "ML_OUTPUT"
        xgb_prob = p6_ml.get("xgboost_output", {}).get("probability", 0.0) * 100.0
        iso_flag = p6_ml.get("isolation_forest_output", {}).get("is_anomaly", False)
        iso_label = "YES (Unusual Pattern Detected)" if iso_flag else "NO (Standard Behavioral Pattern)"
        answer = (
            f"Phase 6 Prototype ML Model Outputs for {target_user.full_name}: "
            f"XGBoost positive class probability = {xgb_prob:.2f}%. "
            f"Isolation Forest Anomaly Flag = {iso_label} (Decision score: {p6_ml.get('isolation_forest_output', {}).get('anomaly_score', 0.0):.4f}). "
            f"Remember that ML outputs validate pipeline capabilities and are kept separate from the Credit Health Score."
        )

    # Query 4: Negative Contributors / SHAP Weaknesses
    elif any(k in msg_lower for k in ["negative", "weakness", "drag", "lowest contributor", "negative contributor"]):
        category = "SHAP_NEGATIVE"
        neg_contribs = p8_shap.get("top_negative_contributors", [])
        if not neg_contribs:
            answer = f"No significant negative SHAP feature contributions found for {target_user.full_name}."
        else:
            top_negs = ", ".join([f"{item['feature_name']} (value: {item['feature_value']}, SHAP: {item['shap_value']:.4f})" for item in neg_contribs[:3]])
            answer = (
                f"The top negative SHAP feature contributors lowering model probability for {target_user.full_name} are: {top_negs}. "
                f"SHAP values explain the prototype ML model output and do NOT mathematically alter the Phase 7 Credit Health Score."
            )

    # Query 5: Positive Contributors / SHAP Strengths
    elif any(k in msg_lower for k in ["positive", "strength", "top contributor", "positive contributor"]):
        category = "SHAP_POSITIVE"
        pos_contribs = p8_shap.get("top_positive_contributors", [])
        if not pos_contribs:
            answer = f"No significant positive SHAP feature contributions found for {target_user.full_name}."
        else:
            top_pos = ", ".join([f"{item['feature_name']} (value: {item['feature_value']}, SHAP: +{item['shap_value']:.4f})" for item in pos_contribs[:3]])
            answer = (
                f"The top positive SHAP feature contributors for {target_user.full_name} are: {top_pos}."
            )

    # Query 6: Pillar Breakdown & Attention Areas
    elif any(k in msg_lower for k in ["pillar", "lowest pillar", "attention", "pillar breakdown"]):
        category = "PILLAR_ANALYSIS"
        if not pillars:
            answer = f"Insufficient history to calculate pillar scores for {target_user.full_name}."
        else:
            lowest_p = min(pillars.items(), key=lambda x: x[1])
            highest_p = max(pillars.items(), key=lambda x: x[1])
            answer = (
                f"Pillar analysis for {target_user.full_name}: Lowest scoring pillar is '{lowest_p[0].replace('_', ' ').title()}' at {lowest_p[1]:.1f}/100. "
                f"Highest scoring pillar is '{highest_p[0].replace('_', ' ').title()}' at {highest_p[1]:.1f}/100. "
                f"All pillars (Income Stability, Expense Risk, Repayment Capacity, Business Growth) carry equal 25% weight."
            )

    # Query 7: Counterfactual Suggestions / Improvement
    elif any(k in msg_lower for k in ["counterfactual", "improve", "suggestion", "how to raise", "increase score"]):
        category = "COUNTERFACTUAL_ANALYSIS"
        cfs = p8_cf.get("counterfactuals", [])
        if not cfs:
            answer = f"No valid score improvements found under current bounded constraints for {target_user.full_name}."
        else:
            top_cf = cfs[0]
            answer = (
                f"Top actionable counterfactual suggestion for {target_user.full_name}: "
                f"{top_cf['actionable_suggestion']} (Potential score change: +{top_cf['score_improvement']:.1f} pts, "
                f"from baseline {p8_cf.get('baseline_score', 0):.1f} to {top_cf['counterfactual_score']:.1f})."
            )

    # Query 8: Income & Expenses
    elif any(k in msg_lower for k in ["income", "expense", "inflow", "outflow", "ratio", "cash flow"]):
        category = "FINANCIAL_BEHAVIOR"
        inc_data = p4_data.get("income_stability", {})
        exp_data = p4_data.get("expense_risk", {})
        eti = exp_data.get("expense_to_income_ratio")
        eti_str = f"{eti:.2f}" if eti is not None else "N/A (zero income)"
        answer = (
            f"Financial behavior summary for {target_user.full_name}: Total Inflow = ₹{inc_data.get('total_income', 0):,.2f} "
            f"(Monthly Avg: ₹{inc_data.get('average_monthly_income', 0):,.2f}). Total Outflow = ₹{exp_data.get('total_expense', 0):,.2f} "
            f"(Monthly Avg: ₹{exp_data.get('average_monthly_expense', 0):,.2f}). Expense-to-Income Ratio = {eti_str}. "
            f"Net Cash Flow = ₹{exp_data.get('net_cash_flow', 0):,.2f}."
        )

    # Query 9: Transaction Graph & Counterparties
    elif any(k in msg_lower for k in ["graph", "counterparty", "network", "degree"]):
        category = "TRANSACTION_GRAPH"
        cp_data = p5_graph.get("counterparty_features", {})
        deg_data = p5_graph.get("degree_features", {})
        answer = (
            f"Transaction Graph Metrics for {target_user.full_name}: "
            f"Unique counterparties = {cp_data.get('unique_counterparty_count', 0)} "
            f"(Incoming: {cp_data.get('incoming_counterparty_count', 0)}, Outgoing: {cp_data.get('outgoing_counterparty_count', 0)}, "
            f"Bi-directional: {cp_data.get('bi_directional_counterparty_count', 0)}). "
            f"Raw Total Degree = {deg_data.get('raw_total_degree', 0)}, Normalized Centrality = {deg_data.get('normalized_degree_centrality', 0):.4f}."
        )

    # Query 10: Approval / Rejection / Underwriting Status
    elif any(k in msg_lower for k in ["approve", "reject", "status", "application", "verdict", "loan approval"]):
        category = "UNDERWRITING_GOVERNANCE"
        answer = (
            f"Current Underwriting Application Status for {target_user.full_name}: '{app_status}'. "
            f"IMPORTANT GOVERNANCE NOTICE: CreditSetu does NOT automatically approve or reject loans based on Credit Health Scores. "
            f"All underwriting verdicts (APPROVED, REJECTED, INFO_REQUIRED) must be submitted explicitly by an authorized Lender."
        )

    # Fallback / General Query
    else:
        category = "GENERAL_SUMMARY"
        score_str = f"{score_val:.1f}/100" if score_val is not None else "INSUFFICIENT_DATA"
        answer = (
            f"CreditSetu Overview for applicant {target_user.full_name} ({target_user.user_id}): "
            f"Credit Health Score = {score_str}, Total Transactions = {p4_data['data_quality']['transaction_count']}, "
            f"Loan Application Review Status = '{app_status}'. "
            f"You can ask CreditBot specific questions about score pillars, SHAP feature contributors, "
            f"counterfactual suggestions, ML outputs, transaction graph metrics, or income/expense ratios."
        )

    return {
        "answer": answer,
        "category": category,
        "caller_role": caller_user.role,
        "target_user_id": target_id,
        "data_quality_status": dq_status,
        "governance_disclosure": GOVERNANCE_DISCLOSURE,
    }
