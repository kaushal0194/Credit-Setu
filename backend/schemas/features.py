"""
CreditSetu Feature Engineering Schemas – Phase 4
================================================
Pydantic schemas representing extracted financial behavioral feature sets.
"""

from typing import Optional
from pydantic import BaseModel, ConfigDict


class DataQualitySchema(BaseModel):
    transaction_count: int
    earliest_transaction_date: Optional[str] = None
    latest_transaction_date: Optional[str] = None
    days_of_history: int
    sufficient_history: bool
    missing_balance_count: int


class IncomeStabilityFeaturesSchema(BaseModel):
    total_income: float
    income_transaction_count: int
    average_income_per_transaction: Optional[float] = None
    average_monthly_income: float
    income_frequency_per_month: float
    active_inflow_months: int
    zero_inflow_months: int
    income_coefficient_of_variation: Optional[float] = None


class ExpenseRiskFeaturesSchema(BaseModel):
    total_expense: float
    expense_transaction_count: int
    average_expense_per_transaction: Optional[float] = None
    average_monthly_expense: float
    expense_to_income_ratio: Optional[float] = None
    high_expense_period_ratio: Optional[float] = None
    net_cash_flow: float


class RepaymentCapacityFeaturesSchema(BaseModel):
    average_balance: Optional[float] = None
    minimum_balance: Optional[float] = None
    ending_balance: Optional[float] = None
    cash_buffer_ratio: Optional[float] = None


class BusinessGrowthFeaturesSchema(BaseModel):
    inflow_growth_trend_proxy: Optional[float] = None
    transaction_volume_trend_proxy: Optional[float] = None
    net_cash_flow_trend: Optional[str] = "NEUTRAL"


class FeatureSetResponseSchema(BaseModel):
    feature_version: str
    user_id: str
    as_of_date: str
    data_quality: DataQualitySchema
    income_stability: IncomeStabilityFeaturesSchema
    expense_risk: ExpenseRiskFeaturesSchema
    repayment_capacity: RepaymentCapacityFeaturesSchema
    business_growth: BusinessGrowthFeaturesSchema

    model_config = ConfigDict(from_attributes=True)
