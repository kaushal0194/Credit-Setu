"""
CreditSetu CreditBot Schemas – Phase 9
=======================================
Pydantic schemas for CreditBot conversational queries and responses.
"""

from typing import Optional
from pydantic import BaseModel, Field


class CreditBotChatRequestSchema(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000, description="User or Lender conversational question")
    applicant_id: Optional[str] = Field(None, description="Target applicant ID when query is issued by an authenticated LENDER")


class CreditBotChatResponseSchema(BaseModel):
    answer: str
    category: str
    caller_role: str
    target_user_id: str
    data_quality_status: str
    governance_disclosure: str
