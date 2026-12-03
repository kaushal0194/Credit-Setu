"""
CreditSetu Transaction Schemas – Phase 3
========================================
Pydantic schemas for transaction ingestion, validation, and retrieval responses.
"""

from enum import Enum
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class TransactionTypeEnum(str, Enum):
    CREDIT = "CREDIT"
    DEBIT = "DEBIT"


class TransactionIngestSchema(BaseModel):
    transaction_id: str = Field(..., min_length=1, max_length=64)
    transaction_date: str = Field(..., description="Date string in ISO or YYYY-MM-DD / DD-MM-YYYY format")
    transaction_type: str = Field(..., description="CREDIT/DEBIT or aliases (CR, DR, income, expense)")
    amount: float = Field(..., gt=0, description="Positive transaction amount")
    description: Optional[str] = Field(None, max_length=255)
    balance_after_transaction: Optional[float] = None


class MockAARequestSchema(BaseModel):
    consent_handle: Optional[str] = Field("MOCK_CONSENT_123456", description="Mock Account Aggregator Consent Token")
    aa_provider: Optional[str] = Field("MOCK_AA_SANDBOX", description="Mock Provider Name")
    transactions: List[TransactionIngestSchema]


class TransactionResponseSchema(BaseModel):
    transaction_id: str
    user_id: str
    transaction_date: datetime
    transaction_type: str
    amount: float
    description: Optional[str] = None
    balance_after_transaction: Optional[float] = None
    source: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class IngestionSummarySchema(BaseModel):
    status: str
    source: str
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    accepted_transaction_ids: List[str]
    rejection_details: List[dict] = []
