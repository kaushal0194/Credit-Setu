"""
CreditSetu Explainability & Counterfactual Pydantic Schemas – Phase 8
=====================================================================
Pydantic response models for SHAP model explanations and counterfactual score sensitivity endpoints.
"""

from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class FeatureContributionSchema(BaseModel):
    feature_name: str = Field(..., description="Name of the Phase 6 feature")
    feature_value: float = Field(..., description="Extracted feature value for user")
    shap_value: float = Field(..., description="Computed SHAP contribution value")
    direction: str = Field(..., description="Direction of contribution: positive, negative, or neutral")
    explanation: str = Field(..., description="Human-readable explanation of feature direction")


class ShapExplanationResponse(BaseModel):
    explainability_engine_version: str = Field("1.0", description="Version of explainability engine")
    model_version: str = Field("1.0", description="Phase 6 model version")
    feature_schema_version: str = Field("1.0", description="Feature schema version")
    user_id: str = Field(..., description="Authenticated user ID")
    as_of_date: Optional[str] = Field(None, description="Temporal analysis cutoff date")
    model_name: str = Field("xgboost_behavioral_v1", description="Explained model name")
    raw_prediction: int = Field(..., description="XGBoost raw binary prediction (0 or 1)")
    positive_class_probability: float = Field(..., description="Predicted positive class probability")
    base_value: float = Field(..., description="SHAP explainer baseline (expected) value")
    data_quality: Dict[str, Any] = Field(..., description="Data quality metrics")
    top_positive_contributors: List[FeatureContributionSchema] = Field(..., description="Top 5 positive feature contributors")
    top_negative_contributors: List[FeatureContributionSchema] = Field(..., description="Top 5 negative feature contributors")
    ranked_contributions: List[FeatureContributionSchema] = Field(..., description="All feature contributions ranked by magnitude")
    shap_disclosure: str = Field(..., description="Mandatory SHAP governance disclosure")
    dataset_disclosure: str = Field(..., description="Synthetic training data disclosure")


class CounterfactualChangeSchema(BaseModel):
    changed_feature: str = Field(..., description="Name of modified Phase 4 feature")
    original_value: Any = Field(..., description="Original baseline feature value")
    proposed_value: Any = Field(..., description="Proposed counterfactual feature value")
    absolute_change: Optional[float] = Field(None, description="Absolute difference (proposed - original)")
    percentage_change: Optional[float] = Field(None, description="Percentage change where applicable")
    affected_pillars: List[str] = Field(..., description="Phase 7 pillar(s) directly impacted by change")
    counterfactual_score: float = Field(..., description="Recalculated Credit Health Score (0-100)")
    score_improvement: float = Field(..., description="Calculated score delta (counterfactual - baseline)")
    actionable_suggestion: str = Field(..., description="Non-prescriptive feature-level actionable suggestion")
    constraint_status: str = Field("VALID_BOUNDED_CHANGE", description="Constraint verification status")


class CounterfactualResponse(BaseModel):
    counterfactual_engine_version: str = Field("1.0", description="Counterfactual engine version")
    score_engine_version: str = Field("1.0", description="Phase 7 score engine version")
    user_id: str = Field(..., description="Authenticated user ID")
    as_of_date: Optional[str] = Field(None, description="Temporal cutoff date")
    baseline_score: Optional[float] = Field(None, description="Current Phase 7 Credit Health Score")
    data_quality: Dict[str, Any] = Field(..., description="Data quality metadata")
    status: str = Field(..., description="SUFFICIENT or INSUFFICIENT_DATA")
    counterfactuals: List[CounterfactualChangeSchema] = Field(..., description="List of valid bounded counterfactual suggestions")
    counterfactual_disclosure: str = Field(..., description="Mandatory counterfactual governance disclosure")
    dataset_disclosure: str = Field(..., description="Synthetic data disclosure")
