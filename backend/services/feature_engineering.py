"""
CreditSetu Feature Engineering Pipeline – Phase 4 (Corrected)
=============================================================
Deterministic, explainable feature extraction service that converts stored Phase 3
transaction records into structured financial behavioral metrics.

Feature Version: 1.0

Engineering Decisions / Formula Corrections:
  1. average_monthly_income = total_income / 3.0 (based on 90-day window divided into three 30-day periods).
  2. average_monthly_expense = total_expense / 3.0 (based on 90-day window divided into three 30-day periods).
  3. high_expense_period_ratio uses 1.5 * average_monthly_expense threshold across 30-day periods.
  4. Income CV is calculated across the three 30-day inflow sub-periods.
  5. Strict Data Leakage Prevention: Evaluates transactions only up to `as_of_date` cutoff.
  6. Insufficient History Policy: Safely handles empty/short history without arbitrary zero-filling or crashing.
"""

import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional

FEATURE_VERSION = "1.0"


def parse_cutoff_date(as_of_date_str: Optional[str]) -> datetime:
    """Parses optional as_of_date string or returns current UTC time."""
    if not as_of_date_str:
        return datetime.utcnow()

    cleaned = as_of_date_str.strip()
    date_formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ]
    res = None
    for fmt in date_formats:
        try:
            res = datetime.strptime(cleaned, fmt)
            break
        except ValueError:
            continue

    if res is None:
        try:
            res = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        except ValueError:
            res = datetime.utcnow()

    if res.tzinfo is not None:
        res = res.replace(tzinfo=None)

    return res


def extract_user_features(
    db,
    user_id: str,
    as_of_date_str: Optional[str] = None,
) -> Dict:
    """
    Main Feature Extraction Pipeline.
    Reads stored Transaction records for `user_id` up to `as_of_date` cutoff,
    computes deterministic behavioral features, and returns structured feature dictionary.
    """
    cutoff_date = parse_cutoff_date(as_of_date_str)

    # 1. Retrieve transactions belonging strictly to user_id, up to cutoff_date
    if not hasattr(db, "list_user_transactions"):
        from repositories.sqlite_repo import SQLiteRepository

        db = SQLiteRepository(db)

    tx_query = db.list_user_transactions(
        user_id=user_id,
        end_date=cutoff_date,
        ascending=True,
    )

    total_tx_count = len(tx_query)

    # Handle Empty Transaction History safely
    if total_tx_count == 0:
        return {
            "feature_version": FEATURE_VERSION,
            "user_id": user_id,
            "as_of_date": cutoff_date.isoformat(),
            "data_quality": {
                "transaction_count": 0,
                "earliest_transaction_date": None,
                "latest_transaction_date": None,
                "days_of_history": 0,
                "sufficient_history": False,
                "missing_balance_count": 0,
            },
            "income_stability": {
                "total_income": 0.0,
                "income_transaction_count": 0,
                "average_income_per_transaction": None,
                "average_monthly_income": 0.0,
                "income_frequency_per_month": 0.0,
                "active_inflow_months": 0,
                "zero_inflow_months": 3,
                "income_coefficient_of_variation": None,
            },
            "expense_risk": {
                "total_expense": 0.0,
                "expense_transaction_count": 0,
                "average_expense_per_transaction": None,
                "average_monthly_expense": 0.0,
                "expense_to_income_ratio": None,
                "high_expense_period_ratio": 0.0,
                "net_cash_flow": 0.0,
            },
            "repayment_capacity": {
                "average_balance": None,
                "minimum_balance": None,
                "ending_balance": None,
                "cash_buffer_ratio": None,
            },
            "business_growth": {
                "inflow_growth_trend_proxy": None,
                "transaction_volume_trend_proxy": None,
                "net_cash_flow_trend": "NEUTRAL",
            },
        }

    # Data Quality & History Metadata
    earliest_date = tx_query[0].transaction_date
    latest_date = tx_query[-1].transaction_date
    days_of_history = max((latest_date - earliest_date).days, 1)
    sufficient_history = total_tx_count >= 3
    missing_balance_count = sum(1 for tx in tx_query if tx.balance_after_transaction is None)

    # Filter to transactions within 90-day window ending at cutoff_date
    window_start = cutoff_date - timedelta(days=90)
    window_txs = [tx for tx in tx_query if window_start <= tx.transaction_date <= cutoff_date]

    # Sub-periods (P1, P2, P3 - 30 days each)
    p1_start = cutoff_date - timedelta(days=90)
    p2_start = cutoff_date - timedelta(days=60)
    p3_start = cutoff_date - timedelta(days=30)

    p1_txs = [tx for tx in tx_query if p1_start <= tx.transaction_date < p2_start]
    p2_txs = [tx for tx in tx_query if p2_start <= tx.transaction_date < p3_start]
    p3_txs = [tx for tx in tx_query if p3_start <= tx.transaction_date <= cutoff_date]

    p1_credits = sum(float(tx.amount) for tx in p1_txs if tx.transaction_type == "CREDIT")
    p2_credits = sum(float(tx.amount) for tx in p2_txs if tx.transaction_type == "CREDIT")
    p3_credits = sum(float(tx.amount) for tx in p3_txs if tx.transaction_type == "CREDIT")

    p1_debits = sum(float(tx.amount) for tx in p1_txs if tx.transaction_type == "DEBIT")
    p2_debits = sum(float(tx.amount) for tx in p2_txs if tx.transaction_type == "DEBIT")
    p3_debits = sum(float(tx.amount) for tx in p3_txs if tx.transaction_type == "DEBIT")

    p1_net = p1_credits - p1_debits
    p3_net = p3_credits - p3_debits

    # Separate CREDIT and DEBIT transaction records across full history
    credit_txs = [tx for tx in tx_query if tx.transaction_type == "CREDIT"]
    debit_txs = [tx for tx in tx_query if tx.transaction_type == "DEBIT"]

    credit_amounts = [float(tx.amount) for tx in credit_txs]
    debit_amounts = [float(tx.amount) for tx in debit_txs]

    # --- 1. Income Stability Features ---
    total_income = round(sum(credit_amounts), 2)
    income_tx_count = len(credit_amounts)
    avg_income_per_tx = (
        round(total_income / income_tx_count, 2) if income_tx_count > 0 else None
    )
    # Corrected: Average Monthly Income = total_income / 3
    avg_monthly_income = round(total_income / 3.0, 2)

    income_freq_per_month = round((income_tx_count / max(days_of_history, 1)) * 30.0, 2)

    period_credits = [p1_credits, p2_credits, p3_credits]
    active_inflow_months = sum(1 for c in period_credits if c > 0)
    zero_inflow_months = 3 - active_inflow_months

    # Coefficient of Variation across the three 30-day inflow sub-periods
    income_cv = None
    mean_period_income = total_income / 3.0
    if mean_period_income > 0:
        var = sum((c - mean_period_income) ** 2 for c in period_credits) / 3.0
        std_dev = math.sqrt(var)
        income_cv = round(std_dev / mean_period_income, 4)

    # --- 2. Expense Risk Features ---
    total_expense = round(sum(debit_amounts), 2)
    expense_tx_count = len(debit_amounts)
    avg_expense_per_tx = (
        round(total_expense / expense_tx_count, 2) if expense_tx_count > 0 else None
    )
    # Corrected: Average Monthly Expense = total_expense / 3
    avg_monthly_expense = round(total_expense / 3.0, 2)

    expense_to_income_ratio = (
        round(total_expense / total_income, 4) if total_income > 0 else None
    )
    net_cash_flow = round(total_income - total_expense, 2)

    # High Expense Period Ratio using corrected avg_monthly_expense threshold
    high_expense_period_ratio = 0.0
    if avg_monthly_expense > 0:
        high_exp_threshold = 1.5 * avg_monthly_expense
        high_exp_count = sum(1 for d in [p1_debits, p2_debits, p3_debits] if d > high_exp_threshold)
        high_expense_period_ratio = round(high_exp_count / 3.0, 4)

    # --- 3. Repayment Capacity Proxies ---
    balance_list = [
        float(tx.balance_after_transaction)
        for tx in tx_query
        if tx.balance_after_transaction is not None
    ]

    avg_balance = (
        round(sum(balance_list) / len(balance_list), 2)
        if len(balance_list) > 0
        else None
    )
    min_balance = round(min(balance_list), 2) if len(balance_list) > 0 else None
    ending_balance = (
        round(balance_list[-1], 2) if len(balance_list) > 0 else None
    )

    cash_buffer_ratio = (
        round(avg_balance / avg_monthly_expense, 4)
        if (avg_balance is not None and avg_monthly_expense > 0)
        else None
    )

    # --- 4. Business Growth Proxies (Period-over-Period Trend P3 vs P1) ---
    inflow_growth_proxy = None
    if p1_credits > 0:
        inflow_growth_proxy = round(
            (p3_credits - p1_credits) / p1_credits, 4
        )

    p1_tx_cnt = len(p1_txs)
    p3_tx_cnt = len(p3_txs)

    tx_vol_growth_proxy = None
    if p1_tx_cnt > 0:
        tx_vol_growth_proxy = round(
            (p3_tx_cnt - p1_tx_cnt) / p1_tx_cnt, 4
        )

    net_cash_flow_trend = "NEUTRAL"
    if p3_net > p1_net:
        net_cash_flow_trend = "POSITIVE"
    elif p3_net < p1_net:
        net_cash_flow_trend = "NEGATIVE"

    # Return Structured Feature Dictionary
    return {
        "feature_version": FEATURE_VERSION,
        "user_id": user_id,
        "as_of_date": cutoff_date.isoformat(),
        "data_quality": {
            "transaction_count": total_tx_count,
            "earliest_transaction_date": earliest_date.isoformat(),
            "latest_transaction_date": latest_date.isoformat(),
            "days_of_history": days_of_history,
            "sufficient_history": sufficient_history,
            "missing_balance_count": missing_balance_count,
        },
        "income_stability": {
            "total_income": total_income,
            "income_transaction_count": income_tx_count,
            "average_income_per_transaction": avg_income_per_tx,
            "average_monthly_income": avg_monthly_income,
            "income_frequency_per_month": income_freq_per_month,
            "active_inflow_months": active_inflow_months,
            "zero_inflow_months": zero_inflow_months,
            "income_coefficient_of_variation": income_cv,
        },
        "expense_risk": {
            "total_expense": total_expense,
            "expense_transaction_count": expense_tx_count,
            "average_expense_per_transaction": avg_expense_per_tx,
            "average_monthly_expense": avg_monthly_expense,
            "expense_to_income_ratio": expense_to_income_ratio,
            "high_expense_period_ratio": high_expense_period_ratio,
            "net_cash_flow": net_cash_flow,
        },
        "repayment_capacity": {
            "average_balance": avg_balance,
            "minimum_balance": min_balance,
            "ending_balance": ending_balance,
            "cash_buffer_ratio": cash_buffer_ratio,
        },
        "business_growth": {
            "inflow_growth_trend_proxy": inflow_growth_proxy,
            "transaction_volume_trend_proxy": tx_vol_growth_proxy,
            "net_cash_flow_trend": net_cash_flow_trend,
        },
    }
