"""
CreditSetu SQLite Repository Adapter (Local Offline Test Mode Only)
===================================================================
Implements the exact same repository interface over SQLAlchemy/SQLite for
offline unit tests when DATABASE_BACKEND=sqlite is explicitly configured.
Never used when ENVIRONMENT=production.
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Set, Tuple

from sqlalchemy import or_
from sqlalchemy.orm import Session

from models.application import LoanApplication, generate_application_id
from models.transaction import Transaction
from models.user import User, generate_user_id
from repositories.models import (
    DuplicateRecordError,
    LoanApplicationRecord,
    TransactionRecord,
    UserRecord,
    parse_decimal,
    to_naive_utc,
)


class SQLiteRepository:
    """SQLAlchemy-backed repository used only in explicit offline test mode."""

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _to_user(u: Optional[User]) -> Optional[UserRecord]:
        if not u:
            return None
        return UserRecord(
            user_id=u.user_id,
            email=u.email,
            full_name=u.full_name,
            hashed_password=u.hashed_password,
            role=u.role,
            created_at=to_naive_utc(u.created_at) or datetime.utcnow(),
        )

    @staticmethod
    def _to_tx(t: Optional[Transaction]) -> Optional[TransactionRecord]:
        if not t:
            return None
        return TransactionRecord(
            transaction_id=t.transaction_id,
            user_id=t.user_id,
            transaction_date=to_naive_utc(t.transaction_date),
            transaction_type=t.transaction_type,
            amount=parse_decimal(t.amount) or Decimal("0.00"),
            description=t.description,
            balance_after_transaction=parse_decimal(t.balance_after_transaction),
            source=t.source,
            created_at=to_naive_utc(t.created_at) or datetime.utcnow(),
        )

    @staticmethod
    def _to_app(a: Optional[LoanApplication]) -> Optional[LoanApplicationRecord]:
        if not a:
            return None
        return LoanApplicationRecord(
            application_id=a.application_id,
            applicant_id=a.applicant_id,
            lender_id=a.lender_id,
            status=a.status,
            requested_amount=parse_decimal(a.requested_amount) or Decimal("0.00"),
            assigned_credit_limit=parse_decimal(a.assigned_credit_limit),
            underwriter_notes=a.underwriter_notes,
            created_at=to_naive_utc(a.created_at) or datetime.utcnow(),
            updated_at=to_naive_utc(a.updated_at) or datetime.utcnow(),
            applicant_name=a.applicant.full_name if a.applicant else None,
            applicant_email=a.applicant.email if a.applicant else None,
            lender_name=a.lender.full_name if a.lender else None,
        )

    # Users
    def get_user_by_id(self, user_id: str) -> Optional[UserRecord]:
        return self._to_user(self.db.query(User).filter(User.user_id == user_id).first())

    def get_user_by_email(self, email: str) -> Optional[UserRecord]:
        return self._to_user(
            self.db.query(User).filter(User.email == email.strip().lower()).first()
        )

    def create_user(
        self,
        email: str,
        full_name: str,
        hashed_password: str,
        role: str = "END_USER",
        user_id: Optional[str] = None,
        created_at: Optional[datetime] = None,
    ) -> UserRecord:
        norm_email = email.strip().lower()
        if self.get_user_by_email(norm_email):
            raise DuplicateRecordError("Email is already registered")
        new_user = User(
            user_id=user_id or generate_user_id(),
            email=norm_email,
            full_name=full_name,
            hashed_password=hashed_password,
            role=role,
            created_at=to_naive_utc(created_at) or datetime.utcnow(),
        )
        self.db.add(new_user)
        self.db.commit()
        self.db.refresh(new_user)
        return self._to_user(new_user)

    def get_first_end_user(self) -> Optional[UserRecord]:
        return self._to_user(self.db.query(User).filter(User.role == "END_USER").first())

    def list_end_users(
        self, search: Optional[str] = None, page: int = 1, page_size: int = 20
    ) -> Tuple[List[UserRecord], int]:
        q = self.db.query(User).filter(User.role == "END_USER")
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            q = q.filter(
                or_(
                    User.full_name.ilike(term),
                    User.email.ilike(term),
                    User.user_id.ilike(term),
                )
            )
        total = q.count()
        rows = (
            q.order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return [self._to_user(u) for u in rows], total

    # Transactions
    def get_existing_transaction_ids(self, candidate_ids: List[str]) -> Set[str]:
        if not candidate_ids:
            return set()
        rows = (
            self.db.query(Transaction.transaction_id)
            .filter(Transaction.transaction_id.in_(candidate_ids))
            .all()
        )
        return {r[0] for r in rows}

    def create_transactions_batch(self, transactions: List[TransactionRecord]) -> int:
        if not transactions:
            return 0
        objs = [
            Transaction(
                transaction_id=tx.transaction_id,
                user_id=tx.user_id,
                transaction_date=to_naive_utc(tx.transaction_date),
                transaction_type=tx.transaction_type,
                amount=tx.amount,
                description=tx.description,
                balance_after_transaction=tx.balance_after_transaction,
                source=tx.source,
                created_at=to_naive_utc(tx.created_at) or datetime.utcnow(),
            )
            for tx in transactions
        ]
        self.db.add_all(objs)
        self.db.commit()
        return len(objs)

    def list_user_transactions(
        self,
        user_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        ascending: bool = False,
        limit: Optional[int] = None,
    ) -> List[TransactionRecord]:
        q = self.db.query(Transaction).filter(Transaction.user_id == user_id)
        if start_date is not None:
            q = q.filter(Transaction.transaction_date >= to_naive_utc(start_date))
        if end_date is not None:
            q = q.filter(Transaction.transaction_date <= to_naive_utc(end_date))
        q = q.order_by(
            Transaction.transaction_date.asc() if ascending else Transaction.transaction_date.desc()
        )
        if limit is not None:
            q = q.limit(limit)
        return [self._to_tx(t) for t in q.all()]

    def count_user_transactions(self, user_id: str) -> int:
        return self.db.query(Transaction).filter(Transaction.user_id == user_id).count()

    # Loan Applications
    def get_application_by_id(self, application_id: str) -> Optional[LoanApplicationRecord]:
        return self._to_app(
            self.db.query(LoanApplication)
            .filter(LoanApplication.application_id == application_id)
            .first()
        )

    def get_latest_application_for_applicant(
        self, applicant_id: str
    ) -> Optional[LoanApplicationRecord]:
        return self._to_app(
            self.db.query(LoanApplication)
            .filter(LoanApplication.applicant_id == applicant_id)
            .order_by(LoanApplication.updated_at.desc())
            .first()
        )

    def create_application(
        self,
        applicant_id: str,
        lender_id: Optional[str] = None,
        status: str = "SUBMITTED",
        requested_amount: Decimal = Decimal("0.00"),
        assigned_credit_limit: Optional[Decimal] = None,
        underwriter_notes: Optional[str] = None,
        application_id: Optional[str] = None,
        applicant_name: Optional[str] = None,
        applicant_email: Optional[str] = None,
        lender_name: Optional[str] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None,
    ) -> LoanApplicationRecord:
        now = datetime.utcnow()
        rec = LoanApplication(
            application_id=application_id or generate_application_id(),
            applicant_id=applicant_id,
            lender_id=lender_id,
            status=status,
            requested_amount=requested_amount,
            assigned_credit_limit=assigned_credit_limit,
            underwriter_notes=underwriter_notes,
            created_at=to_naive_utc(created_at) or now,
            updated_at=to_naive_utc(updated_at) or now,
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return self._to_app(rec)

    def update_application_verdict(
        self,
        application_id: str,
        status: str,
        lender_id: str,
        lender_name: Optional[str] = None,
        assigned_credit_limit: Optional[Decimal] = None,
        underwriter_notes: Optional[str] = None,
    ) -> Optional[LoanApplicationRecord]:
        rec = (
            self.db.query(LoanApplication)
            .filter(LoanApplication.application_id == application_id)
            .first()
        )
        if not rec:
            return None
        rec.status = status
        if assigned_credit_limit is not None:
            rec.assigned_credit_limit = assigned_credit_limit
        if underwriter_notes is not None:
            rec.underwriter_notes = underwriter_notes
        rec.lender_id = lender_id
        rec.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(rec)
        return self._to_app(rec)

    def list_applications(self, limit: int = 100) -> List[LoanApplicationRecord]:
        rows = (
            self.db.query(LoanApplication)
            .order_by(LoanApplication.updated_at.desc())
            .limit(limit)
            .all()
        )
        return [self._to_app(a) for a in rows]
