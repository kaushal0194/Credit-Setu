"""
CreditSetu ML Model Inference Router – Phase 6
===============================================
Authenticated API routes for executing ML model inference (XGBoost & Isolation Forest).
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from repositories.provider import get_repo
from repositories.models import UserRecord
from routes.auth import get_current_user
from schemas.ml_features import MLInferenceResponseSchema
from services.ml_engine import predict_user_ml_outputs

router = APIRouter()


@router.post(
    "/ml/predict",
    response_model=MLInferenceResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Execute Deterministic ML Model Inference",
    description=(
        "Requires JWT Bearer Authentication. Returns raw model outputs from XGBoost "
        "(prototype classifier) and Isolation Forest (anomaly detector) for the authenticated user. "
        "Strictly does NOT compute a 0–100 Credit Health Score or loan approval decisions."
    ),
)
def run_ml_inference(
    as_of_date: Optional[str] = Query(
        None,
        description="ISO-8601 formatted cutoff timestamp for model inference. Defaults to current UTC time.",
    ),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Runs ML model inference strictly for `current_user.user_id`.
    """
    ml_response = predict_user_ml_outputs(
        db=db,
        user_id=current_user.user_id,
        as_of_date_str=as_of_date,
    )
    return ml_response
