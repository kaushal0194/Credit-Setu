"""
CreditSetu ML Model Schemas – Phase 6
======================================
Pydantic response schemas for Machine Learning model outputs.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, ConfigDict


class XGBoostOutputSchema(BaseModel):
    model_name: str
    raw_prediction: int
    probability: float


class IsolationForestOutputSchema(BaseModel):
    model_name: str
    anomaly_label: int
    anomaly_score: float
    is_anomaly: bool


class MLInferenceResponseSchema(BaseModel):
    model_version: str
    feature_schema_version: str
    user_id: str
    as_of_date: str
    dataset_disclosure: str
    data_quality: Dict[str, Any]
    xgboost_output: XGBoostOutputSchema
    isolation_forest_output: IsolationForestOutputSchema

    model_config = ConfigDict(from_attributes=True)
