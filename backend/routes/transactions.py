"""
CreditSetu Transaction API Routes – Phase 3
===========================================
Endpoints for CSV transaction upload, Mock Account Aggregator simulation,
and authenticated transaction retrieval.
"""

import io
import csv
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from repositories.provider import get_repo
from repositories.models import UserRecord
from schemas.transaction import (
    MockAARequestSchema,
    TransactionResponseSchema,
    IngestionSummarySchema,
)
from routes.auth import get_current_user
from services.transaction_ingestion import ingest_transaction_records

router = APIRouter(prefix="/api/v1/transactions", tags=["Transactions"])

REQUIRED_CSV_COLUMNS = {"transaction_id", "transaction_date", "transaction_type", "amount"}
MAX_CSV_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB safety limit for prototype


@router.post(
    "/upload-csv",
    response_model=IngestionSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest bank/UPI transaction CSV",
)
async def upload_transaction_csv(
    file: UploadFile = File(...),
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Ingests a CSV file containing transaction records for the authenticated user.
    Strict Security: Transaction ownership is enforced using the authenticated JWT `user_id`.
    Any `user_id` column inside the CSV file is ignored to prevent identity spoofing.
    """
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only .csv files are supported.",
        )

    # Read CSV file contents
    content = await file.read()

    if len(content) > MAX_CSV_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"CSV file exceeds max allowed prototype size limit of {MAX_CSV_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    if not content or not content.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded CSV file is empty.",
        )

    try:
        text_stream = io.StringIO(content.decode("utf-8-sig"))
        reader = csv.DictReader(text_stream)
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse CSV content: {str(err)}",
        )

    # Validate header column names
    fieldnames = set(field.strip() for field in (reader.fieldnames or []))
    missing_cols = REQUIRED_CSV_COLUMNS - fieldnames
    if missing_cols:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV is missing required header columns: {sorted(list(missing_cols))}",
        )

    rows = list(reader)
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file contains headers but no data rows.",
        )

    # Process batch via shared ingestion pipeline
    result = ingest_transaction_records(
        db=db,
        user_id=current_user.user_id,
        raw_records=rows,
        source="CSV_UPLOAD",
    )

    return result


@router.post(
    "/mock-account-aggregator",
    response_model=IngestionSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest transactions via MOCK Account Aggregator interface",
)
def mock_account_aggregator_ingest(
    payload: MockAARequestSchema,
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    MOCK Account Aggregator Endpoint (DEMO ONLY).
    Simulates transaction data ingestion via RBI Account Aggregator consent pipeline.
    Passes records through the exact same validation and storage pipeline as CSV.
    """
    raw_records = [tx.model_dump() for tx in payload.transactions]
    if not raw_records:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mock AA payload must contain at least one transaction record.",
        )

    result = ingest_transaction_records(
        db=db,
        user_id=current_user.user_id,
        raw_records=raw_records,
        source="MOCK_ACCOUNT_AGGREGATOR",
    )

    return result


@router.get(
    "",
    response_model=List[TransactionResponseSchema],
    summary="Retrieve authenticated user's stored transactions",
)
def get_user_transactions(
    current_user: UserRecord = Depends(get_current_user),
    db=Depends(get_repo),
):
    """
    Retrieves stored transaction records for the current authenticated user.
    STRICT ISOLATION: A user can ONLY access their own transactions.
    """
    return db.list_user_transactions(user_id=current_user.user_id, ascending=False)
