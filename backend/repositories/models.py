"""
CreditSetu Domain Record Models & Serialization Helpers
=======================================================
Database-agnostic domain objects matching the existing API contracts, with
exact Decimal financial precision and UTC datetime normalization.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Optional
import uuid


class DuplicateRecordError(Exception):
    """Raised when attempting to create a document with an ID/key that already exists."""


class RepositoryError(Exception):
    """Raised on unexpected Firestore/persistence errors."""


def generate_user_id() -> str:
    """Generates a unique CreditSetu user ID string, e.g. USR_A1B2C3D4E5F6."""
    return f"USR_{uuid.uuid4().hex[:12].upper()}"


def generate_application_id() -> str:
    """Generates a unique application ID string, e.g. APP_A1B2C3D4E5F6."""
    return f"APP_{uuid.uuid4().hex[:12].upper()}"


def to_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalizes any datetime (or ISO string) to naive UTC datetime for consistent comparisons."""
    if dt is None:
        return None
    if isinstance(dt, str):
        parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        dt = parsed
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def to_aware_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalizes a datetime to timezone-aware UTC for Firestore storage."""
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def decimal_to_str(val: Optional[Any]) -> Optional[str]:
    """Serializes Decimal/float/int to an exact 2-decimal-place string for Firestore."""
    if val is None:
        return None
    if isinstance(val, Decimal):
        return str(val.quantize(Decimal("0.01")))
    try:
        return str(Decimal(str(val)).quantize(Decimal("0.01")))
    except (InvalidOperation, TypeError, ValueError):
        return None


def parse_decimal(val: Optional[Any]) -> Optional[Decimal]:
    """Deserializes stored string/number back into an exact Decimal."""
    if val is None:
        return None
    if isinstance(val, Decimal):
        return val.quantize(Decimal("0.01"))
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None


@dataclass
class UserRecord:
    user_id: str
    email: str
    full_name: str
    hashed_password: str
    role: str = "END_USER"
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


@dataclass
class TransactionRecord:
    transaction_id: str
    user_id: str
    transaction_date: datetime
    transaction_type: str
    amount: Decimal
    description: Optional[str] = None
    balance_after_transaction: Optional[Decimal] = None
    source: str = "CSV_UPLOAD"
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "transaction_id": self.transaction_id,
            "user_id": self.user_id,
            "transaction_date": self.transaction_date.isoformat() if self.transaction_date else None,
            "transaction_type": self.transaction_type,
            "amount": float(self.amount) if isinstance(self.amount, Decimal) else self.amount,
            "description": self.description,
            "balance_after_transaction": (
                float(self.balance_after_transaction)
                if isinstance(self.balance_after_transaction, Decimal)
                else self.balance_after_transaction
            ),
            "source": self.source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


@dataclass
class LoanApplicationRecord:
    application_id: str
    applicant_id: str
    lender_id: Optional[str] = None
    status: str = "SUBMITTED"
    requested_amount: Decimal = Decimal("0.00")
    assigned_credit_limit: Optional[Decimal] = None
    underwriter_notes: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    applicant_name: Optional[str] = None
    applicant_email: Optional[str] = None
    lender_name: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "application_id": self.application_id,
            "applicant_id": self.applicant_id,
            "applicant_name": self.applicant_name,
            "applicant_email": self.applicant_email,
            "lender_id": self.lender_id,
            "lender_name": self.lender_name,
            "status": self.status,
            "requested_amount": (
                float(self.requested_amount)
                if isinstance(self.requested_amount, Decimal)
                else self.requested_amount
            ),
            "assigned_credit_limit": (
                float(self.assigned_credit_limit)
                if isinstance(self.assigned_credit_limit, Decimal)
                else self.assigned_credit_limit
            ),
            "underwriter_notes": self.underwriter_notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
