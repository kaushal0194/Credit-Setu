"""
CreditSetu SQLite -> Cloud Firestore Migration Script
====================================================
Safely migrates existing SQLite data (`users`, `transactions`, `loan_applications`)
to Cloud Firestore for project `creditsetu11` using Firebase Admin SDK.

Features:
  - `--dry-run` mode (reads SQLite & inspects Firestore without writing anything)
  - Pre-migration Firestore inspection (counts existing documents)
  - Duplicate detection & safe retry (skips existing IDs by default)
  - Explicit confirmation required before any overwrite (`--overwrite`)
  - Relationship validation (`transactions.user_id`, `loan_applications.applicant_id/lender_id`)
  - Record count validation after migration
  - Preserves document IDs, UTC timestamps, and Decimal financial precision
  - Never deletes or mutates source SQLite records

Usage:
  python backend/scripts/migrate_sqlite_to_firestore.py --dry-run
  python backend/scripts/migrate_sqlite_to_firestore.py
  python backend/scripts/migrate_sqlite_to_firestore.py --overwrite
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Set, Tuple

# Ensure backend/ is importable regardless of working directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from repositories.models import (
    LoanApplicationRecord,
    TransactionRecord,
    UserRecord,
    decimal_to_str,
    parse_decimal,
    to_aware_utc,
    to_naive_utc,
)

DEFAULT_SQLITE_PATH = os.path.join(BACKEND_DIR, "creditsetu.db")
BATCH_SIZE = 400


def _parse_dt(val) -> datetime:
    if val is None:
        return datetime.utcnow()
    if isinstance(val, datetime):
        return to_naive_utc(val)
    s = str(val).strip()
    if " " in s and "T" not in s:
        s = s.replace(" ", "T", 1)
    return to_naive_utc(datetime.fromisoformat(s))


def load_sqlite_records(
    sqlite_path: str,
) -> Tuple[List[UserRecord], List[TransactionRecord], List[LoanApplicationRecord]]:
    """Reads all records from SQLite in read-only mode without modifying the source DB."""
    if not os.path.isfile(sqlite_path):
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    conn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()

        users: List[UserRecord] = []
        for row in cur.execute("SELECT * FROM users").fetchall():
            users.append(
                UserRecord(
                    user_id=row["user_id"],
                    email=row["email"].lower(),
                    full_name=row["full_name"],
                    hashed_password=row["hashed_password"],
                    role=row["role"],
                    created_at=_parse_dt(row["created_at"]),
                )
            )

        transactions: List[TransactionRecord] = []
        for row in cur.execute("SELECT * FROM transactions").fetchall():
            transactions.append(
                TransactionRecord(
                    transaction_id=row["transaction_id"],
                    user_id=row["user_id"],
                    transaction_date=_parse_dt(row["transaction_date"]),
                    transaction_type=row["transaction_type"],
                    amount=parse_decimal(row["amount"]) or Decimal("0.00"),
                    description=row["description"],
                    balance_after_transaction=parse_decimal(row["balance_after_transaction"]),
                    source=row["source"],
                    created_at=_parse_dt(row["created_at"]),
                )
            )

        user_map = {u.user_id: u for u in users}
        applications: List[LoanApplicationRecord] = []
        for row in cur.execute("SELECT * FROM loan_applications").fetchall():
            applicant = user_map.get(row["applicant_id"])
            lender = user_map.get(row["lender_id"]) if row["lender_id"] else None
            applications.append(
                LoanApplicationRecord(
                    application_id=row["application_id"],
                    applicant_id=row["applicant_id"],
                    lender_id=row["lender_id"],
                    status=row["status"],
                    requested_amount=parse_decimal(row["requested_amount"]) or Decimal("0.00"),
                    assigned_credit_limit=parse_decimal(row["assigned_credit_limit"]),
                    underwriter_notes=row["underwriter_notes"],
                    created_at=_parse_dt(row["created_at"]),
                    updated_at=_parse_dt(row["updated_at"]),
                    applicant_name=applicant.full_name if applicant else None,
                    applicant_email=applicant.email if applicant else None,
                    lender_name=lender.full_name if lender else None,
                )
            )

        return users, transactions, applications
    finally:
        conn.close()


def validate_relationships(
    users: List[UserRecord],
    transactions: List[TransactionRecord],
    applications: List[LoanApplicationRecord],
) -> List[str]:
    """Validates foreign-key integrity in source SQLite records prior to migration."""
    issues: List[str] = []
    user_ids: Set[str] = {u.user_id for u in users}

    for tx in transactions:
        if tx.user_id not in user_ids:
            issues.append(
                f"Orphan transaction '{tx.transaction_id}': user_id '{tx.user_id}' not found in users."
            )

    for app in applications:
        if app.applicant_id not in user_ids:
            issues.append(
                f"Orphan application '{app.application_id}': applicant_id '{app.applicant_id}' not found in users."
            )
        if app.lender_id and app.lender_id not in user_ids:
            issues.append(
                f"Orphan application '{app.application_id}': lender_id '{app.lender_id}' not found in users."
            )

    return issues


def inspect_firestore_counts(client) -> Dict[str, int]:
    """Inspects existing document counts in target Firestore collections."""
    counts: Dict[str, int] = {}
    for col_name in ("users", "transactions", "loan_applications"):
        res = client.collection(col_name).count().get()
        counts[col_name] = int(res[0][0].value) if res and res[0] else 0
    return counts


def _existing_doc_ids(client, collection_name: str, doc_ids: List[str]) -> Set[str]:
    if not doc_ids:
        return set()
    col = client.collection(collection_name)
    found: Set[str] = set()
    for i in range(0, len(doc_ids), 100):
        refs = [col.document(did) for did in doc_ids[i : i + 100]]
        for snap in client.get_all(refs):
            if snap.exists:
                found.add(snap.id)
    return found


def _serialize_user(u: UserRecord) -> Dict:
    return {
        "user_id": u.user_id,
        "email": u.email.lower(),
        "full_name": u.full_name,
        "hashed_password": u.hashed_password,
        "role": u.role,
        "created_at": to_aware_utc(u.created_at),
    }


def _serialize_tx(tx: TransactionRecord) -> Dict:
    return {
        "transaction_id": tx.transaction_id,
        "user_id": tx.user_id,
        "transaction_date": to_aware_utc(tx.transaction_date),
        "transaction_type": tx.transaction_type,
        "amount": decimal_to_str(tx.amount),
        "description": tx.description,
        "balance_after_transaction": decimal_to_str(tx.balance_after_transaction),
        "source": tx.source,
        "created_at": to_aware_utc(tx.created_at),
    }


def _serialize_app(app: LoanApplicationRecord) -> Dict:
    return {
        "application_id": app.application_id,
        "applicant_id": app.applicant_id,
        "applicant_name": app.applicant_name,
        "applicant_email": app.applicant_email,
        "lender_id": app.lender_id,
        "lender_name": app.lender_name,
        "status": app.status,
        "requested_amount": decimal_to_str(app.requested_amount) or "0.00",
        "assigned_credit_limit": decimal_to_str(app.assigned_credit_limit),
        "underwriter_notes": app.underwriter_notes,
        "created_at": to_aware_utc(app.created_at),
        "updated_at": to_aware_utc(app.updated_at),
    }


def migrate_collection(
    client,
    collection_name: str,
    items: List[Tuple[str, Dict]],
    overwrite: bool,
    dry_run: bool,
) -> Dict[str, int]:
    """Migrates a single collection using chunked batch writes with duplicate detection."""
    doc_ids = [doc_id for doc_id, _ in items]
    existing_ids = _existing_doc_ids(client, collection_name, doc_ids)

    to_create: List[Tuple[str, Dict]] = []
    to_overwrite: List[Tuple[str, Dict]] = []
    skipped = 0

    for doc_id, payload in items:
        if doc_id in existing_ids:
            if overwrite:
                to_overwrite.append((doc_id, payload))
            else:
                skipped += 1
        else:
            to_create.append((doc_id, payload))

    if not dry_run:
        col = client.collection(collection_name)
        ops = [("create", did, data) for did, data in to_create] + [
            ("set", did, data) for did, data in to_overwrite
        ]
        for i in range(0, len(ops), BATCH_SIZE):
            batch = client.batch()
            for op_type, did, data in ops[i : i + BATCH_SIZE]:
                ref = col.document(did)
                if op_type == "create":
                    batch.create(ref, data)
                else:
                    batch.set(ref, data)
            batch.commit()

    return {
        "source": len(items),
        "existing_duplicates": len(existing_ids),
        "created": len(to_create),
        "overwritten": len(to_overwrite),
        "skipped": skipped,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate CreditSetu SQLite DB to Cloud Firestore.")
    parser.add_argument("--sqlite-path", default=DEFAULT_SQLITE_PATH, help="Path to SQLite .db file")
    parser.add_argument("--dry-run", action="store_true", help="Inspect and validate without writing to Firestore")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing Firestore documents with matching IDs")
    parser.add_argument("--confirm-overwrite", action="store_true", help="Non-interactive confirmation for --overwrite")
    args = parser.parse_args()

    print(f"[1/5] Reading SQLite source (read-only): {args.sqlite_path}")
    users, transactions, applications = load_sqlite_records(args.sqlite_path)
    print(f"      Found: users={len(users)}, transactions={len(transactions)}, loan_applications={len(applications)}")

    print("[2/5] Validating source relationships...")
    rel_issues = validate_relationships(users, transactions, applications)
    if rel_issues:
        for issue in rel_issues:
            print(f"  ERROR: {issue}")
        print("Migration aborted due to relationship integrity errors.")
        return 1
    print("      Relationship validation passed (0 issues).")

    from db.firebase_client import get_firebase_config, get_firestore_client

    cfg = get_firebase_config()
    print(f"[3/5] Connecting to Cloud Firestore (project={cfg['project_id']}, db={cfg['database_id']})...")
    client = get_firestore_client()

    before_counts = inspect_firestore_counts(client)
    print(f"      Existing Firestore counts: {before_counts}")

    if args.overwrite and not args.dry_run and not args.confirm_overwrite:
        reply = input("WARNING: --overwrite will replace existing Firestore documents. Type 'YES' to continue: ")
        if reply.strip() != "YES":
            print("Overwrite cancelled by user.")
            return 1

    mode_label = "DRY-RUN" if args.dry_run else "LIVE"
    print(f"[4/5] Running migration ({mode_label})...")

    summary = {
        "users": migrate_collection(
            client,
            "users",
            [(u.user_id, _serialize_user(u)) for u in users],
            overwrite=args.overwrite,
            dry_run=args.dry_run,
        ),
        "transactions": migrate_collection(
            client,
            "transactions",
            [(t.transaction_id, _serialize_tx(t)) for t in transactions],
            overwrite=args.overwrite,
            dry_run=args.dry_run,
        ),
        "loan_applications": migrate_collection(
            client,
            "loan_applications",
            [(a.application_id, _serialize_app(a)) for a in applications],
            overwrite=args.overwrite,
            dry_run=args.dry_run,
        ),
    }

    print("[5/5] Migration Summary:")
    for col_name, stats in summary.items():
        print(f"  - {col_name}: {stats}")

    if not args.dry_run:
        after_counts = inspect_firestore_counts(client)
        print(f"      Post-migration Firestore counts: {after_counts}")
        for col_name, stats in summary.items():
            if after_counts[col_name] < stats["source"]:
                print(
                    f"  WARNING: {col_name} count ({after_counts[col_name]}) < source count ({stats['source']})."
                )
                return 1
        print("      Record count validation passed.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
