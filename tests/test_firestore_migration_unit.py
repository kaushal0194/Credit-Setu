"""
Unit Tests for CreditSetu Firestore Repository, Production Guard, and Migration Script
======================================================================================
Runs 100% locally using an in-memory mock Firestore client (zero cloud writes).
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
SCRIPTS_DIR = os.path.join(BACKEND_DIR, "scripts")
for p in (BACKEND_DIR, SCRIPTS_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from repositories.firestore_repo import FirestoreRepository
from repositories.models import (
    DuplicateRecordError,
    LoanApplicationRecord,
    TransactionRecord,
    UserRecord,
)
from repositories.provider import get_repo
from migrate_sqlite_to_firestore import (
    load_sqlite_records,
    migrate_collection,
    validate_relationships,
)


class _MockSnap:
    def __init__(self, doc_id: str, data: dict | None):
        self.id = doc_id
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return dict(self._data) if self._data is not None else None


class _MockDocRef:
    def __init__(self, store: dict, doc_id: str):
        self._store = store
        self.id = doc_id

    def get(self, transaction=None):
        return _MockSnap(self.id, self._store.get(self.id))

    def create(self, data: dict):
        from google.api_core.exceptions import AlreadyExists

        if self.id in self._store:
            raise AlreadyExists(f"{self.id} exists")
        self._store[self.id] = dict(data)

    def set(self, data: dict):
        self._store[self.id] = dict(data)


class _MockQuery:
    def __init__(self, store: dict, filters=None, order_field=None, desc=False, offset_n=0, limit_n=None):
        self._store = store
        self._filters = filters or []
        self._order_field = order_field
        self._desc = desc
        self._offset_n = offset_n
        self._limit_n = limit_n

    def where(self, filter=None):
        return _MockQuery(
            self._store,
            self._filters + [(filter.field_path, filter.op_string, filter.value)],
            self._order_field,
            self._desc,
            self._offset_n,
            self._limit_n,
        )

    def order_by(self, field, direction=None):
        from google.cloud import firestore

        desc = direction == firestore.Query.DESCENDING
        return _MockQuery(self._store, self._filters, field, desc, self._offset_n, self._limit_n)

    def offset(self, n):
        return _MockQuery(self._store, self._filters, self._order_field, self._desc, n, self._limit_n)

    def limit(self, n):
        return _MockQuery(self._store, self._filters, self._order_field, self._desc, self._offset_n, n)

    def _matched(self):
        rows = []
        for doc_id, data in self._store.items():
            ok = True
            for field, op, val in self._filters:
                v = data.get(field)
                if op == "==" and v != val:
                    ok = False
                elif op == ">=" and not (v >= val):
                    ok = False
                elif op == "<=" and not (v <= val):
                    ok = False
            if ok:
                rows.append((doc_id, data))
        if self._order_field:
            rows.sort(key=lambda r: r[1].get(self._order_field), reverse=self._desc)
        if self._offset_n:
            rows = rows[self._offset_n :]
        if self._limit_n is not None:
            rows = rows[: self._limit_n]
        return rows

    def stream(self):
        return [_MockSnap(doc_id, data) for doc_id, data in self._matched()]

    def count(self):
        matched = self._matched()

        class _CountQuery:
            def get(self_inner):
                val_obj = MagicMock()
                val_obj.value = len(matched)
                return [[val_obj]]

        return _CountQuery()


class _MockCollection(_MockQuery):
    def document(self, doc_id: str):
        return _MockDocRef(self._store, doc_id)


class _MockBatch:
    def __init__(self):
        self._ops = []

    def create(self, ref, data):
        self._ops.append(("create", ref, data))

    def set(self, ref, data):
        self._ops.append(("set", ref, data))

    def commit(self):
        for op, ref, data in self._ops:
            if op == "create":
                ref.create(data)
            else:
                ref.set(data)


class _MockTransaction:
    def update(self, ref, updates: dict):
        if ref.id not in ref._store:
            from google.api_core.exceptions import NotFound

            raise NotFound(ref.id)
        ref._store[ref.id].update(updates)

    def _begin(self, retry_id=None):
        pass

    def _commit(self):
        pass

    def _rollback(self):
        pass

    @property
    def _max_attempts(self):
        return 1

    @property
    def in_progress(self):
        return False

    @property
    def id(self):
        return b"mock-tx"


class _MockFirestoreClient:
    def __init__(self):
        self._collections = {}

    def collection(self, name: str):
        store = self._collections.setdefault(name, {})
        return _MockCollection(store)

    def get_all(self, refs):
        return [ref.get() for ref in refs]

    def batch(self):
        return _MockBatch()

    def transaction(self):
        return _MockTransaction()


def test_firestore_repo_preserves_decimal_datetime_and_relationships():
    client = _MockFirestoreClient()
    repo = FirestoreRepository(client)

    user = repo.create_user(
        email="TestUser@CreditSetu.org",
        full_name="Asha Devi",
        hashed_password="hashed_pw",
        role="END_USER",
        user_id="USR_TEST_001",
    )
    assert user.user_id == "USR_TEST_001"
    assert user.email == "testuser@creditsetu.org"

    with pytest.raises(DuplicateRecordError):
        repo.create_user(
            email="testuser@creditsetu.org",
            full_name="Duplicate",
            hashed_password="pw",
        )

    now = datetime(2026, 1, 15, 10, 30, 0)
    tx1 = TransactionRecord(
        transaction_id="TX_001",
        user_id="USR_TEST_001",
        transaction_date=now - timedelta(days=2),
        transaction_type="CREDIT",
        amount=Decimal("1234.56"),
        description="UPI/SALARY",
        balance_after_transaction=Decimal("5678.90"),
        source="CSV_UPLOAD",
    )
    tx2 = TransactionRecord(
        transaction_id="TX_002",
        user_id="USR_TEST_001",
        transaction_date=now,
        transaction_type="DEBIT",
        amount=Decimal("234.50"),
        description="UPI/RENT",
        balance_after_transaction=Decimal("5444.40"),
        source="CSV_UPLOAD",
    )

    assert repo.create_transactions_batch([tx1, tx2]) == 2
    assert repo.get_existing_transaction_ids(["TX_001", "TX_999"]) == {"TX_001"}
    assert repo.count_user_transactions("USR_TEST_001") == 2

    # Verify exact Decimal preservation in stored Firestore doc and read-back
    raw_tx1 = client.collection("transactions")._store["TX_001"]
    assert raw_tx1["amount"] == "1234.56"
    assert raw_tx1["balance_after_transaction"] == "5678.90"

    fetched = repo.list_user_transactions("USR_TEST_001", ascending=True)
    assert [t.transaction_id for t in fetched] == ["TX_001", "TX_002"]
    assert fetched[0].amount == Decimal("1234.56")
    assert fetched[0].balance_after_transaction == Decimal("5678.90")

    app_rec = repo.create_application(
        applicant_id="USR_TEST_001",
        requested_amount=Decimal("25000.00"),
        applicant_name="Asha Devi",
        applicant_email="testuser@creditsetu.org",
        application_id="APP_TEST_001",
    )
    assert app_rec.status == "SUBMITTED"
    assert repo.get_latest_application_for_applicant("USR_TEST_001").application_id == "APP_TEST_001"


def test_production_guard_forbids_sqlite_fallback(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DATABASE_BACKEND", "sqlite")
    gen = get_repo()
    with pytest.raises(RuntimeError, match="SQLite fallback is prohibited"):
        next(gen)


def test_migration_dry_run_duplicate_detection_and_relationship_validation():
    sqlite_path = os.path.join(BACKEND_DIR, "creditsetu.db")
    users, transactions, applications = load_sqlite_records(sqlite_path)
    assert validate_relationships(users, transactions, applications) == []

    # Relationship validation catches orphan transaction & application
    bad_tx = TransactionRecord(
        transaction_id="TX_ORPHAN",
        user_id="USR_MISSING",
        transaction_date=datetime.utcnow(),
        transaction_type="CREDIT",
        amount=Decimal("10.00"),
    )
    bad_app = LoanApplicationRecord(
        application_id="APP_ORPHAN",
        applicant_id="USR_MISSING",
    )
    issues = validate_relationships(users, [bad_tx], [bad_app])
    assert len(issues) == 2

    # Dry-run never writes to Firestore
    client = _MockFirestoreClient()
    stats = migrate_collection(
        client,
        "users",
        [(u.user_id, {"user_id": u.user_id}) for u in users],
        overwrite=False,
        dry_run=True,
    )
    assert stats["source"] == len(users)
    assert stats["created"] == len(users)
    assert client.collection("users")._store == {}

    # Duplicate detection skips existing doc when overwrite=False
    if users:
        first = users[0]
        client.collection("users")._store[first.user_id] = {"user_id": first.user_id, "marker": "old"}
        stats_live = migrate_collection(
            client,
            "users",
            [(u.user_id, {"user_id": u.user_id, "marker": "new"}) for u in users],
            overwrite=False,
            dry_run=False,
        )
        assert stats_live["existing_duplicates"] == 1
        assert stats_live["skipped"] == 1
        assert client.collection("users")._store[first.user_id]["marker"] == "old"


def test_create_lender_account_via_firestore_repo():
    from create_lender import create_lender_account

    client = _MockFirestoreClient()
    repo = FirestoreRepository(client)

    lender = create_lender_account(
        repo=repo,
        email="Underwriter@NBFC.org",
        full_name="Senior Underwriter",
        password="StrongLenderPassword123!",
    )
    assert lender.role == "LENDER"
    assert lender.email == "underwriter@nbfc.org"
    assert lender.hashed_password != "StrongLenderPassword123!"

    with pytest.raises(DuplicateRecordError):
        create_lender_account(
            repo=repo,
            email="underwriter@nbfc.org",
            full_name="Duplicate Underwriter",
            password="AnotherPassword123!",
        )
