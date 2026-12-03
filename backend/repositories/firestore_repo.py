"""
CreditSetu Cloud Firestore Repository
=====================================
Clean repository layer for all Cloud Firestore persistence operations via
Firebase Admin SDK.

Collections:
  - users              (doc ID = user_id)
  - transactions       (doc ID = transaction_id, enforcing global uniqueness)
  - loan_applications  (doc ID = application_id)
"""

from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Set, Tuple

from google.api_core.exceptions import AlreadyExists, GoogleAPICallError, NotFound
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from repositories.models import (
    DuplicateRecordError,
    LoanApplicationRecord,
    RepositoryError,
    TransactionRecord,
    UserRecord,
    decimal_to_str,
    generate_application_id,
    generate_user_id,
    parse_decimal,
    to_aware_utc,
    to_naive_utc,
)


class FirestoreRepository:
    """Repository encapsulating all Cloud Firestore reads, writes, batches, and transactions."""

    USERS_COLLECTION = "users"
    TRANSACTIONS_COLLECTION = "transactions"
    APPLICATIONS_COLLECTION = "loan_applications"
    BATCH_LIMIT = 450

    def __init__(self, client: firestore.Client):
        self.client = client
        self.users_col = client.collection(self.USERS_COLLECTION)
        self.tx_col = client.collection(self.TRANSACTIONS_COLLECTION)
        self.apps_col = client.collection(self.APPLICATIONS_COLLECTION)

    # ------------------------------------------------------------------
    # Serialization Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _doc_to_user(snap: firestore.DocumentSnapshot) -> Optional[UserRecord]:
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        return UserRecord(
            user_id=data.get("user_id", snap.id),
            email=data["email"],
            full_name=data["full_name"],
            hashed_password=data["hashed_password"],
            role=data.get("role", "END_USER"),
            created_at=to_naive_utc(data.get("created_at")) or datetime.utcnow(),
        )

    @staticmethod
    def _user_to_doc(user: UserRecord) -> Dict:
        return {
            "user_id": user.user_id,
            "email": user.email.lower(),
            "full_name": user.full_name,
            "hashed_password": user.hashed_password,
            "role": user.role,
            "created_at": to_aware_utc(user.created_at or datetime.utcnow()),
        }

    @staticmethod
    def _doc_to_transaction(snap: firestore.DocumentSnapshot) -> Optional[TransactionRecord]:
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        return TransactionRecord(
            transaction_id=data.get("transaction_id", snap.id),
            user_id=data["user_id"],
            transaction_date=to_naive_utc(data["transaction_date"]),
            transaction_type=data["transaction_type"],
            amount=parse_decimal(data["amount"]) or Decimal("0.00"),
            description=data.get("description"),
            balance_after_transaction=parse_decimal(data.get("balance_after_transaction")),
            source=data.get("source", "CSV_UPLOAD"),
            created_at=to_naive_utc(data.get("created_at")) or datetime.utcnow(),
        )

    @staticmethod
    def _transaction_to_doc(tx: TransactionRecord) -> Dict:
        return {
            "transaction_id": tx.transaction_id,
            "user_id": tx.user_id,
            "transaction_date": to_aware_utc(tx.transaction_date),
            "transaction_type": tx.transaction_type,
            "amount": decimal_to_str(tx.amount),
            "description": tx.description,
            "balance_after_transaction": decimal_to_str(tx.balance_after_transaction),
            "source": tx.source,
            "created_at": to_aware_utc(tx.created_at or datetime.utcnow()),
        }

    @staticmethod
    def _doc_to_application(snap: firestore.DocumentSnapshot) -> Optional[LoanApplicationRecord]:
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        return LoanApplicationRecord(
            application_id=data.get("application_id", snap.id),
            applicant_id=data["applicant_id"],
            lender_id=data.get("lender_id"),
            status=data.get("status", "SUBMITTED"),
            requested_amount=parse_decimal(data.get("requested_amount")) or Decimal("0.00"),
            assigned_credit_limit=parse_decimal(data.get("assigned_credit_limit")),
            underwriter_notes=data.get("underwriter_notes"),
            created_at=to_naive_utc(data.get("created_at")) or datetime.utcnow(),
            updated_at=to_naive_utc(data.get("updated_at")) or datetime.utcnow(),
            applicant_name=data.get("applicant_name"),
            applicant_email=data.get("applicant_email"),
            lender_name=data.get("lender_name"),
        )

    @staticmethod
    def _application_to_doc(app_rec: LoanApplicationRecord) -> Dict:
        return {
            "application_id": app_rec.application_id,
            "applicant_id": app_rec.applicant_id,
            "applicant_name": app_rec.applicant_name,
            "applicant_email": app_rec.applicant_email,
            "lender_id": app_rec.lender_id,
            "lender_name": app_rec.lender_name,
            "status": app_rec.status,
            "requested_amount": decimal_to_str(app_rec.requested_amount) or "0.00",
            "assigned_credit_limit": decimal_to_str(app_rec.assigned_credit_limit),
            "underwriter_notes": app_rec.underwriter_notes,
            "created_at": to_aware_utc(app_rec.created_at or datetime.utcnow()),
            "updated_at": to_aware_utc(app_rec.updated_at or datetime.utcnow()),
        }

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------
    def get_user_by_id(self, user_id: str) -> Optional[UserRecord]:
        try:
            snap = self.users_col.document(user_id).get()
            return self._doc_to_user(snap)
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error reading user '{user_id}': {exc}") from exc

    def get_user_by_email(self, email: str) -> Optional[UserRecord]:
        try:
            norm_email = email.strip().lower()
            snaps = list(
                self.users_col.where(filter=FieldFilter("email", "==", norm_email))
                .limit(1)
                .stream()
            )
            if not snaps:
                return None
            return self._doc_to_user(snaps[0])
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error querying user by email: {exc}") from exc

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

        uid = user_id or generate_user_id()
        user = UserRecord(
            user_id=uid,
            email=norm_email,
            full_name=full_name,
            hashed_password=hashed_password,
            role=role,
            created_at=to_naive_utc(created_at) or datetime.utcnow(),
        )
        try:
            self.users_col.document(uid).create(self._user_to_doc(user))
            return user
        except AlreadyExists as exc:
            raise DuplicateRecordError(f"User ID '{uid}' already exists") from exc
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error creating user: {exc}") from exc

    def get_first_end_user(self) -> Optional[UserRecord]:
        try:
            snaps = list(
                self.users_col.where(filter=FieldFilter("role", "==", "END_USER"))
                .limit(1)
                .stream()
            )
            return self._doc_to_user(snaps[0]) if snaps else None
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error fetching first END_USER: {exc}") from exc

    def list_end_users(
        self,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[UserRecord], int]:
        try:
            base_q = self.users_col.where(
                filter=FieldFilter("role", "==", "END_USER")
            ).order_by("created_at", direction=firestore.Query.DESCENDING)

            if search and search.strip():
                term = search.strip().lower()
                matched = []
                for snap in base_q.stream():
                    u = self._doc_to_user(snap)
                    if not u:
                        continue
                    if (
                        term in u.full_name.lower()
                        or term in u.email.lower()
                        or term in u.user_id.lower()
                    ):
                        matched.append(u)
                total = len(matched)
                start = (page - 1) * page_size
                return matched[start : start + page_size], total

            count_res = (
                self.users_col.where(filter=FieldFilter("role", "==", "END_USER"))
                .count()
                .get()
            )
            total = int(count_res[0][0].value) if count_res and count_res[0] else 0
            offset = (page - 1) * page_size
            snaps = list(base_q.offset(offset).limit(page_size).stream())
            users = [u for u in (self._doc_to_user(s) for s in snaps) if u is not None]
            return users, total
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error listing END_USERs: {exc}") from exc

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------
    def get_existing_transaction_ids(self, candidate_ids: List[str]) -> Set[str]:
        """Checks global uniqueness for a list of candidate transaction IDs using batched get_all."""
        if not candidate_ids:
            return set()
        existing: Set[str] = set()
        unique_candidates = list(dict.fromkeys(candidate_ids))
        try:
            for i in range(0, len(unique_candidates), 100):
                chunk = unique_candidates[i : i + 100]
                refs = [self.tx_col.document(tid) for tid in chunk]
                for snap in self.client.get_all(refs):
                    if snap.exists:
                        existing.add(snap.id)
            return existing
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error checking transaction IDs: {exc}") from exc

    def create_transactions_batch(self, transactions: List[TransactionRecord]) -> int:
        """Persists a list of TransactionRecord objects using chunked Firestore batch writes."""
        if not transactions:
            return 0
        written = 0
        try:
            for i in range(0, len(transactions), self.BATCH_LIMIT):
                chunk = transactions[i : i + self.BATCH_LIMIT]
                batch = self.client.batch()
                for tx in chunk:
                    doc_ref = self.tx_col.document(tx.transaction_id)
                    batch.create(doc_ref, self._transaction_to_doc(tx))
                batch.commit()
                written += len(chunk)
            return written
        except AlreadyExists as exc:
            raise DuplicateRecordError(f"Duplicate transaction_id detected during batch write: {exc}") from exc
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error writing transactions batch: {exc}") from exc

    def list_user_transactions(
        self,
        user_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        ascending: bool = False,
        limit: Optional[int] = None,
    ) -> List[TransactionRecord]:
        try:
            query = self.tx_col.where(filter=FieldFilter("user_id", "==", user_id))
            if start_date is not None:
                query = query.where(
                    filter=FieldFilter("transaction_date", ">=", to_aware_utc(start_date))
                )
            if end_date is not None:
                query = query.where(
                    filter=FieldFilter("transaction_date", "<=", to_aware_utc(end_date))
                )

            direction = (
                firestore.Query.ASCENDING if ascending else firestore.Query.DESCENDING
            )
            query = query.order_by("transaction_date", direction=direction)
            if limit is not None:
                query = query.limit(limit)

            snaps = list(query.stream())
            return [t for t in (self._doc_to_transaction(s) for s in snaps) if t is not None]
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error listing transactions for '{user_id}': {exc}") from exc

    def count_user_transactions(self, user_id: str) -> int:
        try:
            res = (
                self.tx_col.where(filter=FieldFilter("user_id", "==", user_id))
                .count()
                .get()
            )
            return int(res[0][0].value) if res and res[0] else 0
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error counting transactions for '{user_id}': {exc}") from exc

    # ------------------------------------------------------------------
    # Loan Applications
    # ------------------------------------------------------------------
    def get_application_by_id(self, application_id: str) -> Optional[LoanApplicationRecord]:
        try:
            snap = self.apps_col.document(application_id).get()
            return self._doc_to_application(snap)
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error reading application '{application_id}': {exc}") from exc

    def get_latest_application_for_applicant(
        self, applicant_id: str
    ) -> Optional[LoanApplicationRecord]:
        try:
            snaps = list(
                self.apps_col.where(filter=FieldFilter("applicant_id", "==", applicant_id))
                .order_by("updated_at", direction=firestore.Query.DESCENDING)
                .limit(1)
                .stream()
            )
            return self._doc_to_application(snaps[0]) if snaps else None
        except GoogleAPICallError as exc:
            raise RepositoryError(
                f"Firestore error reading latest application for '{applicant_id}': {exc}"
            ) from exc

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
        app_id = application_id or generate_application_id()
        now = datetime.utcnow()
        rec = LoanApplicationRecord(
            application_id=app_id,
            applicant_id=applicant_id,
            lender_id=lender_id,
            status=status,
            requested_amount=parse_decimal(requested_amount) or Decimal("0.00"),
            assigned_credit_limit=parse_decimal(assigned_credit_limit),
            underwriter_notes=underwriter_notes,
            created_at=to_naive_utc(created_at) or now,
            updated_at=to_naive_utc(updated_at) or now,
            applicant_name=applicant_name,
            applicant_email=applicant_email,
            lender_name=lender_name,
        )
        try:
            self.apps_col.document(app_id).create(self._application_to_doc(rec))
            return rec
        except AlreadyExists as exc:
            raise DuplicateRecordError(f"Application ID '{app_id}' already exists") from exc
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error creating application: {exc}") from exc

    def update_application_verdict(
        self,
        application_id: str,
        status: str,
        lender_id: str,
        lender_name: Optional[str] = None,
        assigned_credit_limit: Optional[Decimal] = None,
        underwriter_notes: Optional[str] = None,
    ) -> Optional[LoanApplicationRecord]:
        doc_ref = self.apps_col.document(application_id)

        @firestore.transactional
        def _update_in_tx(transaction: firestore.Transaction) -> Optional[LoanApplicationRecord]:
            snap = doc_ref.get(transaction=transaction)
            if not snap.exists:
                return None
            existing = self._doc_to_application(snap)
            now = datetime.utcnow()
            updates: Dict = {
                "status": status,
                "lender_id": lender_id,
                "lender_name": lender_name,
                "updated_at": to_aware_utc(now),
            }
            if assigned_credit_limit is not None:
                updates["assigned_credit_limit"] = decimal_to_str(assigned_credit_limit)
                existing.assigned_credit_limit = parse_decimal(assigned_credit_limit)
            if underwriter_notes is not None:
                updates["underwriter_notes"] = underwriter_notes
                existing.underwriter_notes = underwriter_notes

            existing.status = status
            existing.lender_id = lender_id
            existing.lender_name = lender_name
            existing.updated_at = now

            transaction.update(doc_ref, updates)
            return existing

        try:
            tx = self.client.transaction()
            return _update_in_tx(tx)
        except NotFound:
            return None
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error updating application '{application_id}': {exc}") from exc

    def list_applications(self, limit: int = 100) -> List[LoanApplicationRecord]:
        try:
            snaps = list(
                self.apps_col.order_by("updated_at", direction=firestore.Query.DESCENDING)
                .limit(limit)
                .stream()
            )
            return [a for a in (self._doc_to_application(s) for s in snaps) if a is not None]
        except GoogleAPICallError as exc:
            raise RepositoryError(f"Firestore error listing applications: {exc}") from exc
