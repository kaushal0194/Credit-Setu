"""
CreditSetu Explainability & Counterfactual Router – Phase 8
============================================================
Authenticated API routes for SHAP explanations of Phase 6 ML outputs
and counterfactual sensitivity analysis for the Phase 7 Credit Health Score.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from repositories.provider import get_repo
from repositories.models import UserRecord
from routes.auth import get_current_user
from schemas.explainability import (
    ShapExplanationResponse,
    CounterfactualResponse,
)
from services.explainability import (
    generate_shap_explanation,
    generate_counterfactual_analysis,
)

router = APIRouter(tags=["Explainability & Counterfactual Engine"])


@router.get(
    "/explain/shap",
    response_model=ShapExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute authenticated user's SHAP feature explanations for Phase 6 model",
    description=(
        "Requires JWT Authentication. Returns ranked SHAP feature contributions explaining "
        "the Phase 6 prototype XGBoost model output. "
        "SHAP values explain the ML model prediction ONLY and do NOT determine the Phase 7 Credit Health Score."
    ),
)
@router.post(
    "/explain/shap",
    response_model=ShapExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute authenticated user's SHAP feature explanations for Phase 6 model",
    description=(
        "Requires JWT Authentication. Returns ranked SHAP feature contributions explaining "
        "the Phase 6 prototype XGBoost model output. "
        "SHAP values explain the ML model prediction ONLY and do NOT determine the Phase 7 Credit Health Score."
    ),
)
def get_shap_explanation(
    as_of_date: Optional[str] = Query(
        None,
        description="ISO-8601 formatted cutoff timestamp. Defaults to current UTC time.",
    ),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Computes SHAP feature explanations strictly for authenticated `current_user.user_id`.
    """
    explanation = generate_shap_explanation(
        db=db,
        user_id=current_user.user_id,
        as_of_date_str=as_of_date,
    )
    return explanation


@router.get(
    "/explain/counterfactuals",
    response_model=CounterfactualResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute authenticated user's counterfactual score sensitivity analysis",
    description=(
        "Requires JWT Authentication. Returns bounded, actionable feature changes that show how "
        "the calculated Phase 7 Credit Health Score responds under existing score engine formulas. "
        "Does NOT mutate database or stored user transactions."
    ),
)
@router.post(
    "/explain/counterfactuals",
    response_model=CounterfactualResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute authenticated user's counterfactual score sensitivity analysis",
    description=(
        "Requires JWT Authentication. Returns bounded, actionable feature changes that show how "
        "the calculated Phase 7 Credit Health Score responds under existing score engine formulas. "
        "Does NOT mutate database or stored user transactions."
    ),
)
def get_counterfactual_analysis(
    as_of_date: Optional[str] = Query(
        None,
        description="ISO-8601 formatted cutoff timestamp. Defaults to current UTC time.",
    ),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Computes counterfactual score analysis strictly for authenticated `current_user.user_id`.
    """
    analysis = generate_counterfactual_analysis(
        db=db,
        user_id=current_user.user_id,
        as_of_date_str=as_of_date,
    )
    return analysis

