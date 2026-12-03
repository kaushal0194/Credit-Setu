"""
CreditSetu Transaction Ingestion Service – Phase 3 (Updated for Global Uniqueness & Fixed Decimal Precision)
========================================================================================================
Internal service for validating, normalizing, and persisting bank/UPI transactions.
Shared by CSV upload and Mock Account Aggregator endpoints.

Engineering Corrections Applied:
  1. `transaction_id` is validated for GLOBAL uniqueness across the entire system database.
  2. `amount` and `balance_after_transaction` are parsed into fixed-precision `Decimal` objects
     quantized to 2 decimal places (`Decimal("0.01")`).
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import List, Dict, Optional
from repositories.models import TransactionRecord

# Controlled normalization mappings
CREDIT_ALIASES = {"CREDIT", "CR", "INCOME", "DEPOSIT"}
DEBIT_ALIASES = {"DEBIT", "DR", "EXPENSE", "WITHDRAWAL"}


def normalize_transaction_type(raw_type: str) -> Optional[str]:
    """
    Normalizes raw transaction type strings into canonical CREDIT or DEBIT internal values.
    Returns None if the type string cannot be recognized.
    """
    if not raw_type or not isinstance(raw_type, str):
        return None

    cleaned = raw_type.strip().upper()
    if cleaned in CREDIT_ALIASES:
        return "CREDIT"
    if cleaned in DEBIT_ALIASES:
        return "DEBIT"
    return None


def parse_transaction_date(raw_date: str) -> Optional[datetime]:
    """
    Parses transaction date strings supporting ISO, YYYY-MM-DD, DD-MM-YYYY, DD/MM/YYYY formats.
    Returns datetime object or None if invalid.
    """
    if isinstance(raw_date, datetime):
        return raw_date

    if not raw_date or not isinstance(raw_date, str):
        return None

    cleaned = raw_date.strip()

    # Try common date format patterns
    date_formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y",
    ]

    for fmt in date_formats:
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue

    # Attempt ISO format parsing via fromisoformat
    try:
        return datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError:
        return None


def ingest_transaction_records(
    db,
    user_id: str,
    raw_records: List[Dict],
    source: str,
) -> Dict:
    """
    Core pipeline: Validates, normalizes, and persists a batch of transaction records.
    Associates all valid records with the authenticated `user_id`.
    Enforces GLOBAL `transaction_id` uniqueness across the entire system.
    Returns an ingestion summary report.
    """
    accepted_ids = []
    rejection_details = []
    transactions_to_add = []

    # System-wide GLOBAL uniqueness check for candidate transaction_ids
    candidate_ids = [
        str(row.get("transaction_id", "")).strip()
        for row in raw_records
        if row.get("transaction_id") is not None and str(row.get("transaction_id", "")).strip()
    ]
    existing_ids = db.get_existing_transaction_ids(candidate_ids)

    batch_seen_ids = set()

    for idx, row in enumerate(raw_records, start=1):
        # 1. Validate transaction_id presence & format
        raw_tx_id = str(row.get("transaction_id", "")).strip() if row.get("transaction_id") is not None else ""
        if not raw_tx_id:
            rejection_details.append({"row": idx, "reason": "Missing transaction_id"})
            continue

        # Check global uniqueness in DB or within current batch
        if raw_tx_id in existing_ids or raw_tx_id in batch_seen_ids:
            rejection_details.append({"row": idx, "transaction_id": raw_tx_id, "reason": "Duplicate transaction_id"})
            continue

        # 2. Validate transaction_date
        raw_date = row.get("transaction_date")
        parsed_date = parse_transaction_date(str(raw_date)) if raw_date is not None else None
        if not parsed_date:
            rejection_details.append({"row": idx, "transaction_id": raw_tx_id, "reason": f"Invalid date format: '{raw_date}'"})
            continue

        # 3. Validate and normalize transaction_type
        raw_type = str(row.get("transaction_type", ""))
        normalized_type = normalize_transaction_type(raw_type)
        if not normalized_type:
            rejection_details.append({"row": idx, "transaction_id": raw_tx_id, "reason": f"Invalid transaction type: '{raw_type}'"})
            continue

        # 4. Validate amount as fixed Decimal (> 0)
        raw_amount = row.get("amount")
        try:
            amount_val = Decimal(str(raw_amount)).quantize(Decimal("0.01"))
            if amount_val <= Decimal("0.00"):
                raise ValueError("Amount must be positive")
        except (TypeError, ValueError, InvalidOperation):
            rejection_details.append({"row": idx, "transaction_id": raw_tx_id, "reason": f"Invalid transaction amount: '{raw_amount}'"})
            continue

        # 5. Parse optional fields
        description = str(row.get("description", "")).strip() if row.get("description") is not None else None
        if description == "":
            description = None

        raw_bal = row.get("balance_after_transaction")
        balance_val = None
        if raw_bal is not None and str(raw_bal).strip() != "":
            try:
                balance_val = Decimal(str(raw_bal)).quantize(Decimal("0.01"))
            except (TypeError, ValueError, InvalidOperation):
                balance_val = None

        # Build valid Transaction instance
        tx_obj = TransactionRecord(
            transaction_id=raw_tx_id,
            user_id=user_id,  # STRICT: Enforce authenticated JWT user identity
            transaction_date=parsed_date,
            transaction_type=normalized_type,
            amount=amount_val,
            description=description,
            balance_after_transaction=balance_val,
            source=source,
        )

        transactions_to_add.append(tx_obj)
        accepted_ids.append(raw_tx_id)
        batch_seen_ids.add(raw_tx_id)

    # Persist all valid records in batch
    if transactions_to_add:
        db.create_transactions_batch(transactions_to_add)

    total_rows = len(raw_records)
    accepted_count = len(accepted_ids)
    rejected_count = len(rejection_details)

    return {
        "status": "success",
        "source": source,
        "total_rows": total_rows,
        "accepted_rows": accepted_count,
        "rejected_rows": rejected_count,
        "accepted_transaction_ids": accepted_ids,
        "rejection_details": rejection_details,
    }
