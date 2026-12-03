"""
CreditSetu Graph Features API Router – Phase 5
===============================================
Authenticated API routes for retrieving deterministic transaction graph features.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from repositories.provider import get_repo
from repositories.models import UserRecord
from routes.auth import get_current_user
from schemas.graph_features import GraphFeatureSetResponseSchema
from services.graph_engine import extract_transaction_graph

router = APIRouter()


@router.get(
    "/graph-features",
    response_model=GraphFeatureSetResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Extract Deterministic Transaction Graph Features",
    description=(
        "Requires JWT Bearer Authentication. Returns graph-derived financial behavioral "
        "features for the authenticated user, evaluating transactions up to an optional "
        "historical cutoff date (`as_of_date`). Does NOT produce credit scores or ML predictions."
    ),
)
def get_user_graph_features(
    as_of_date: Optional[str] = Query(
        None,
        description="ISO-8601 formatted cutoff timestamp for graph construction. Defaults to current UTC time.",
    ),
    window_days: int = Query(
        90,
        ge=1,
        le=365,
        description="Historical window duration in days (default: 90).",
    ),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Retrieves transaction graph features strictly isolated to `current_user.user_id`.
    """
    graph_feature_set = extract_transaction_graph(
        db=db,
        user_id=current_user.user_id,
        as_of_date_str=as_of_date,
        window_days=window_days,
    )
    return graph_feature_set
