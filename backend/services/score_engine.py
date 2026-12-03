"""
CreditSetu Credit Health Score Engine – Phase 7
================================================
Deterministic, explainable Credit Health Score engine that computes 0–100 pillar scores
and a final 0–100 Credit Health Score for authenticated users.

Score Engine Version: 1.0
Pillar Weights Version: 1.0

Official Report Alignment:
  The official CreditSetu project report defines the four behavioral areas:
  1. Income Stability
  2. Expense Risk
  3. Repayment Capacity
  4. Business Growth
  and specifies a 0–100 Credit Health Score.

Engineering Assumptions / Prototype Design Decisions:
  - Exact formulas, thresholds, normalizations, and equal 25/25/25/25 pillar weights
    are ENGINEERING ASSUMPTIONS introduced for this prototype implementation and are NOT
    specified by the official report.
  - Phase 4 behavioral features are the primary deterministic signals for pillar scoring.
  - Phase 5 graph features provide business activity context.
  - Phase 6 ML outputs are intentionally excluded from the mathematical Score Engine v1.0 aggregation because the Phase 6 supervised model was trained on synthetic target labels directly derived from financial input features and therefore does not provide an independently validated real-world credit signal.
  - Minimum history rule: >= 3 transactions required for SUFFICIENT history.
    Otherwise status is INSUFFICIENT_DATA and default fallback scores (null) are returned.
"""

from typing import Dict, Optional
from sqlalchemy.orm import Session

from services.feature_engineering import extract_user_features
from services.graph_engine import extract_transaction_graph
from services.ml_engine import predict_user_ml_outputs

SCORE_ENGINE_VERSION = "1.0"
PILLAR_WEIGHTS_VERSION = "1.0"
DISCLOSURE_TEXT = "Prototype behavioral score. Not a lending decision or loan approval."

# Pillar Weights (Engineering Assumption: Equal 25% weights)
WEIGHT_INCOME_STABILITY = 0.25
WEIGHT_EXPENSE_RISK = 0.25
WEIGHT_REPAYMENT_CAPACITY = 0.25
WEIGHT_BUSINESS_GROWTH = 0.25


def _clip(val: float, min_val: float = 0.0, max_val: float = 100.0) -> float:
    """Helper to clip numeric value to [min_val, max_val]."""
    return max(min_val, min(max_val, val))


def compute_income_stability_pillar(p4_inc: Dict) -> float:
    """
    Computes Income Stability Pillar Score (0 to 100).
    Inputs (Phase 4):
      - total_income
      - average_monthly_income
      - active_inflow_months (0 to 3)
      - income_coefficient_of_variation (lower is better)
      - income_frequency_per_month (higher is more regular)

    Sub-components & Engineering Assumptions:
      1. Income Level Score (30%): avg_monthly_income relative to ₹50,000 reference benchmark.
         clip(avg_monthly_income / 50000.0, 0, 1) * 100
      2. Active Months Score (25%): (active_inflow_months / 3.0) * 100
      3. Income Consistency Score (25%): clip(1.0 - (income_cv or 1.0), 0, 1) * 100
      4. Income Frequency Score (20%): clip(income_frequency_per_month / 4.0, 0, 1) * 100
    """
    total_income = p4_inc.get("total_income", 0.0)
    if total_income == 0.0:
        return 0.0

    avg_monthly_income = p4_inc.get("average_monthly_income", 0.0)
    active_months = p4_inc.get("active_inflow_months", 0)
    income_cv = p4_inc.get("income_coefficient_of_variation")
    freq_per_month = p4_inc.get("income_frequency_per_month", 0.0)

    # 1. Level Score (30%)
    s_level = _clip(avg_monthly_income / 50000.0, 0.0, 1.0) * 100.0

    # 2. Active Months Score (25%)
    s_active = (active_months / 3.0) * 100.0

    # 3. Consistency Score (25%)
    cv_val = 1.0 if income_cv is None else float(income_cv)
    s_consistency = _clip(1.0 - cv_val, 0.0, 1.0) * 100.0

    # 4. Frequency Score (20%)
    s_freq = _clip(freq_per_month / 4.0, 0.0, 1.0) * 100.0

    score = 0.30 * s_level + 0.25 * s_active + 0.25 * s_consistency + 0.20 * s_freq
    return round(_clip(score, 0.0, 100.0), 1)


def compute_expense_risk_pillar(p4_exp: Dict) -> float:
    """
    Computes Expense Risk Pillar Score (0 to 100).
    Higher score indicates lower risk / healthier expense management.

    Inputs (Phase 4):
      - total_expense
      - average_monthly_expense
      - expense_to_income_ratio (lower is better)
      - high_expense_period_ratio (lower is better)
      - net_cash_flow (higher is better)

    Sub-components & Engineering Assumptions:
      1. Expense-to-Income Burden Score (40%):
         ratio <= 0.0 -> 100; ratio >= 1.2 -> 0; linear clip((1.2 - ratio) / 1.2, 0, 1) * 100.
         If ratio is None (0 income): 100 if total_expense == 0 else 0.
      2. High Expense Period Ratio Score (30%): (1.0 - high_expense_period_ratio) * 100.
      3. Net Cash Flow Score (30%):
         clip((net_cash_flow + 15000.0) / 30000.0, 0, 1) * 100.
         (net_cash_flow >= +15,000 -> 100; net_cash_flow <= -15,000 -> 0; net_cash_flow == 0 -> 50).
    """
    total_expense = p4_exp.get("total_expense", 0.0)
    eti_ratio = p4_exp.get("expense_to_income_ratio")
    high_exp_ratio = p4_exp.get("high_expense_period_ratio", 0.0)
    net_cash_flow = p4_exp.get("net_cash_flow", 0.0)

    # 1. ETI Score (40%)
    if eti_ratio is None:
        s_eti = 100.0 if total_expense == 0.0 else 0.0
    else:
        s_eti = _clip((1.2 - float(eti_ratio)) / 1.2, 0.0, 1.0) * 100.0

    # 2. High Expense Period Score (30%)
    s_high_exp = (1.0 - _clip(float(high_exp_ratio), 0.0, 1.0)) * 100.0

    # 3. Net Cash Flow Score (30%)
    s_ncf = _clip((float(net_cash_flow) + 15000.0) / 30000.0, 0.0, 1.0) * 100.0

    score = 0.40 * s_eti + 0.30 * s_high_exp + 0.30 * s_ncf
    return round(_clip(score, 0.0, 100.0), 1)


def compute_repayment_capacity_pillar(p4_rep: Dict, p4_exp: Dict) -> float:
    """
    Computes Repayment Capacity Pillar Score (0 to 100).
    Note: Based on cash flow & liquidity proxies (NOT verified loan repayment history).

    Inputs (Phase 4):
      - average_balance
      - minimum_balance
      - ending_balance
      - cash_buffer_ratio (avg_balance / avg_monthly_expense)

    Sub-components & Engineering Assumptions:
      1. Cash Buffer Ratio Score (40%):
         clip(cash_buffer_ratio / 2.0, 0, 1) * 100.
         (Buffer of 2+ months expense = 100 score).
         If cash_buffer_ratio is None:
           - if avg_balance is None -> 0.0
           - if avg_monthly_expense == 0 and avg_balance > 0 -> 100.0
      2. Average Balance Liquidity Score (30%):
         clip((average_balance or 0.0) / 25000.0, 0, 1) * 100.
      3. Minimum Balance Cushion Score (30%):
         clip((minimum_balance or 0.0) / 5000.0, 0, 1) * 100.
    """
    avg_balance = p4_rep.get("average_balance")
    min_balance = p4_rep.get("minimum_balance")
    buffer_ratio = p4_rep.get("cash_buffer_ratio")
    avg_expense = p4_exp.get("average_monthly_expense", 0.0)

    # 1. Cash Buffer Score (40%)
    if buffer_ratio is not None:
        s_buffer = _clip(float(buffer_ratio) / 2.0, 0.0, 1.0) * 100.0
    else:
        if avg_balance is None:
            s_buffer = 0.0
        elif avg_expense == 0.0 and float(avg_balance) > 0:
            s_buffer = 100.0
        else:
            s_buffer = 0.0

    # 2. Avg Balance Score (30%)
    s_avg_bal = _clip((float(avg_balance) if avg_balance is not None else 0.0) / 25000.0, 0.0, 1.0) * 100.0

    # 3. Min Balance Score (30%)
    s_min_bal = _clip((float(min_balance) if min_balance is not None else 0.0) / 5000.0, 0.0, 1.0) * 100.0

    score = 0.40 * s_buffer + 0.30 * s_avg_bal + 0.30 * s_min_bal
    return round(_clip(score, 0.0, 100.0), 1)


def compute_business_growth_pillar(p4_gro: Dict) -> float:
    """
    Computes Business Growth Pillar Score (0 to 100).
    Note: Based on transaction growth & network activity proxies (NOT proven business ownership).

    Inputs (Phase 4):
      - inflow_growth_trend_proxy (P3 vs P1 growth)
      - transaction_volume_trend_proxy
      - net_cash_flow_trend ("POSITIVE", "NEUTRAL", "NEGATIVE")

    Sub-components & Engineering Assumptions:
      1. Inflow Growth Trend Score (40%):
         If None: 50.0 (neutral).
         Else: clip((inflow_growth_trend_proxy + 0.5) / 1.0, 0, 1) * 100.
      2. Transaction Volume Trend Score (30%):
         If None: 50.0 (neutral).
         Else: clip((transaction_volume_trend_proxy + 0.5) / 1.0, 0, 1) * 100.
      3. Net Cash Flow Trend Score (30%):
         "POSITIVE" -> 100.0, "NEUTRAL" -> 50.0, "NEGATIVE" -> 0.0.
    """
    inflow_growth = p4_gro.get("inflow_growth_trend_proxy")
    vol_growth = p4_gro.get("transaction_volume_trend_proxy")
    ncf_trend = p4_gro.get("net_cash_flow_trend", "NEUTRAL")

    # 1. Inflow Growth Score (40%)
    if inflow_growth is None:
        s_inflow = 50.0
    else:
        s_inflow = _clip((float(inflow_growth) + 0.5) / 1.0, 0.0, 1.0) * 100.0

    # 2. Volume Growth Score (30%)
    if vol_growth is None:
        s_vol = 50.0
    else:
        s_vol = _clip((float(vol_growth) + 0.5) / 1.0, 0.0, 1.0) * 100.0

    # 3. Net Cash Flow Trend Score (30%)
    trend_str = str(ncf_trend).upper() if ncf_trend else "NEUTRAL"
    if trend_str == "POSITIVE":
        s_trend = 100.0
    elif trend_str == "NEGATIVE":
        s_trend = 0.0
    else:
        s_trend = 50.0

    score = 0.40 * s_inflow + 0.30 * s_vol + 0.30 * s_trend
    return round(_clip(score, 0.0, 100.0), 1)


def calculate_credit_health_score(
    db: Session,
    user_id: str,
    as_of_date_str: Optional[str] = None,
) -> Dict:
    """
    Consumes Phase 4 behavioral features + Phase 5 graph features + Phase 6 ML outputs
    and produces deterministic pillar scores and final Credit Health Score (0–100).
    """
    # 1. Extract Phase 4 features
    p4_data = extract_user_features(db=db, user_id=user_id, as_of_date_str=as_of_date_str)

    # 2. Extract Phase 5 graph features
    p5_data = extract_transaction_graph(db=db, user_id=user_id, as_of_date_str=as_of_date_str)

    # 3. Extract Phase 6 ML outputs (validates consumption of Phase 6 pipeline)
    p6_data = predict_user_ml_outputs(db=db, user_id=user_id, as_of_date_str=as_of_date_str)

    dq = p4_data.get("data_quality", {})
    tx_count = dq.get("transaction_count", 0)
    sufficient_history = dq.get("sufficient_history", False)
    as_of_date = p4_data.get("as_of_date")

    # Check for insufficient history / empty data
    if tx_count < 3 or not sufficient_history:
        status_str = "INSUFFICIENT_DATA"
        final_score = None
        pillar_scores = None
    else:
        status_str = "SUFFICIENT"
        p4_inc = p4_data.get("income_stability", {})
        p4_exp = p4_data.get("expense_risk", {})
        p4_rep = p4_data.get("repayment_capacity", {})
        p4_gro = p4_data.get("business_growth", {})

        income_stability = compute_income_stability_pillar(p4_inc)
        expense_risk = compute_expense_risk_pillar(p4_exp)
        repayment_capacity = compute_repayment_capacity_pillar(p4_rep, p4_exp)
        business_growth = compute_business_growth_pillar(p4_gro)

        raw_final = (
            WEIGHT_INCOME_STABILITY * income_stability
          + WEIGHT_EXPENSE_RISK * expense_risk
          + WEIGHT_REPAYMENT_CAPACITY * repayment_capacity
          + WEIGHT_BUSINESS_GROWTH * business_growth
        )
        final_score = round(_clip(raw_final, 0.0, 100.0), 1)
        pillar_scores = {
            "income_stability": income_stability,
            "expense_risk": expense_risk,
            "repayment_capacity": repayment_capacity,
            "business_growth": business_growth,
        }

    return {
        "score_engine_version": SCORE_ENGINE_VERSION,
        "pillar_weights_version": PILLAR_WEIGHTS_VERSION,
        "user_id": user_id,
        "as_of_date": as_of_date,
        "credit_health_score": final_score,
        "pillar_scores": pillar_scores,
        "data_quality": {
            "transaction_count": tx_count,
            "sufficient_history": sufficient_history,
            "status": status_str,
        },
        "disclosure": DISCLOSURE_TEXT,
    }
