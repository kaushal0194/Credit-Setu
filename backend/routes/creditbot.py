"""
CreditSetu CreditBot API Router – Phase 9
==========================================
Authenticated API router for CreditBot conversational query assistant.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from repositories.provider import get_repo
from repositories.models import UserRecord
from routes.auth import get_current_user
from schemas.creditbot import (
    CreditBotChatRequestSchema,
    CreditBotChatResponseSchema,
)
from services.creditbot_engine import process_creditbot_query

router = APIRouter(prefix="/api/v1/creditbot", tags=["CreditBot Conversational Engine"])


@router.post(
    "/chat",
    response_model=CreditBotChatResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Submit conversational query to CreditBot AI assistant",
    description=(
        "Requires JWT Bearer Authentication. "
        "Allows END_USER to query their own profile data, and LENDER to query authorized applicant data. "
        "Strictly grounded in actual CreditSetu analytical engine data."
    ),
)
def chat_with_creditbot(
    payload: CreditBotChatRequestSchema,
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Executes conversational query against CreditBot engine.
    """
    result = process_creditbot_query(
        db=db,
        caller_user=current_user,
        message=payload.message,
        applicant_id_param=payload.applicant_id,
    )

    if result.get("data_quality_status") == "DENIED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=result["answer"],
        )
    elif result.get("data_quality_status") == "NOT_FOUND":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result["answer"],
        )

    return result
