"""
CreditSetu Credit Health Score Schemas – Phase 7
===============================================
Pydantic response models for authenticated Credit Health Score API.
"""

from typing import Optional
from pydantic import BaseModel, Field


class PillarScoresSchema(BaseModel):
    income_stability: float = Field(..., ge=0.0, le=100.0, description="Income Stability pillar score (0-100)")
    expense_risk: float = Field(..., ge=0.0, le=100.0, description="Expense Risk pillar score (0-100)")
    repayment_capacity: float = Field(..., ge=0.0, le=100.0, description="Repayment Capacity pillar score (0-100)")
    business_growth: float = Field(..., ge=0.0, le=100.0, description="Business Growth pillar score (0-100)")


class DataQualityScoreSchema(BaseModel):
    transaction_count: int = Field(..., ge=0, description="Total transactions evaluated up to cutoff date")
    sufficient_history: bool = Field(..., description="Whether transaction history meets minimum requirement (>= 3)")
    status: str = Field(..., description="Data quality evaluation status: 'SUFFICIENT' or 'INSUFFICIENT_DATA'")


class CreditHealthScoreResponseSchema(BaseModel):
    score_engine_version: str = Field(..., json_schema_extra={"example": "1.0"})
    pillar_weights_version: str = Field(..., json_schema_extra={"example": "1.0"})
    user_id: str = Field(..., json_schema_extra={"example": "USR_12345"})
    as_of_date: str = Field(..., json_schema_extra={"example": "2026-09-29T10:00:00"})
    credit_health_score: Optional[float] = Field(None, description="Final Credit Health Score (0-100)")
    pillar_scores: Optional[PillarScoresSchema] = Field(None)
    data_quality: DataQualityScoreSchema
    disclosure: str = Field(..., json_schema_extra={"example": "Prototype behavioral score. Not a lending decision or loan approval."})
