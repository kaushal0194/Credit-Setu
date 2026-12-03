"""
CreditSetu Feature Engineering API Routes – Phase 4
===================================================
Endpoints for extracting and previewing financial behavioral feature sets.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from repositories.provider import get_repo
from repositories.models import UserRecord
from schemas.features import FeatureSetResponseSchema
from routes.auth import get_current_user
from services.feature_engineering import extract_user_features

router = APIRouter(prefix="/api/v1/features", tags=["Feature Engineering"])


@router.get(
    "",
    response_model=FeatureSetResponseSchema,
    summary="Extract deterministic behavioral features for current user",
)
def get_user_features(
    as_of_date: Optional[str] = Query(
        None,
        description="Optional cutoff date (YYYY-MM-DD or ISO string) to prevent future data leakage",
    ),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Computes deterministic financial behavioral features across the four core areas:
    1. Income Stability
    2. Expense Risk
    3. Repayment Capacity Proxies
    4. Business Growth Proxies

    STRICT SECURITY: Features are extracted ONLY for the authenticated JWT user.
    NO CREDIT SCORE or ML PREDICTIONS are generated.
    """
    feature_set = extract_user_features(
        db=db,
        user_id=current_user.user_id,
        as_of_date_str=as_of_date,
    )
    return feature_set
