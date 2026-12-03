"""
CreditSetu Credit Health Score Router – Phase 7
==============================================
Authenticated API route for computing Credit Health Score (0–100).
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from repositories.provider import get_repo
from repositories.models import UserRecord
from routes.auth import get_current_user
from schemas.score import CreditHealthScoreResponseSchema
from services.score_engine import calculate_credit_health_score

router = APIRouter(tags=["Credit Health Score Engine"])


@router.get(
    "/api/v1/score",
    response_model=CreditHealthScoreResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Compute authenticated user's Credit Health Score (0-100)",
    description=(
        "Requires JWT Bearer Authentication. Returns four 0–100 pillar scores and final 0–100 "
        "Credit Health Score for the authenticated user. "
        "Strictly user isolated; never accepts an arbitrary user_id parameter."
    ),
)
def get_credit_health_score(
    as_of_date: Optional[str] = Query(
        None,
        description="ISO-8601 formatted cutoff timestamp for score calculation. Defaults to current UTC time.",
    ),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Calculates Credit Health Score strictly for `current_user.user_id`.
    """
    score_response = calculate_credit_health_score(
        db=db,
        user_id=current_user.user_id,
        as_of_date_str=as_of_date,
    )
    return score_response
