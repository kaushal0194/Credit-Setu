"""
CreditSetu Administrative LENDER Provisioning CLI
=================================================
Securely provisions a LENDER account directly through FirestoreRepository.
Never exposes an HTTP endpoint and never prints passwords or password hashes.

Usage:
  python backend/scripts/create_lender.py --email underwriter@nbfc.org --full-name "Senior Underwriter"
"""

import argparse
import getpass
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.security import hash_password
from repositories.models import DuplicateRecordError, UserRecord

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_lender_account(
    repo,
    email: str,
    full_name: str,
    password: str,
) -> UserRecord:
    """Validates inputs and provisions a LENDER account via the provided repository."""
    norm_email = email.strip().lower()
    if not EMAIL_REGEX.match(norm_email):
        raise ValueError("Invalid email address format.")

    clean_name = full_name.strip()
    if len(clean_name) < 2 or len(clean_name) > 100:
        raise ValueError("Full name must be between 2 and 100 characters.")

    if not password or len(password) < 8 or len(password) > 128:
        raise ValueError("Lender password must be between 8 and 128 characters.")

    return repo.create_user(
        email=norm_email,
        full_name=clean_name,
        hashed_password=hash_password(password),
        role="LENDER",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Admin CLI to provision a CreditSetu LENDER account in Cloud Firestore."
    )
    parser.add_argument("--email", required=True, help="Lender email address")
    parser.add_argument("--full-name", required=True, help="Lender full name")
    args = parser.parse_args()

    password = getpass.getpass("Enter LENDER password (min 8 chars): ")
    confirm = getpass.getpass("Confirm LENDER password: ")
    if password != confirm:
        print("ERROR: Passwords do not match.", file=sys.stderr)
        return 1

    from db.firebase_client import get_firebase_config, get_firestore_client
    from repositories.firestore_repo import FirestoreRepository

    cfg = get_firebase_config()
    client = get_firestore_client()
    repo = FirestoreRepository(client)

    try:
        user = create_lender_account(
            repo=repo,
            email=args.email,
            full_name=args.full_name,
            password=password,
        )
    except DuplicateRecordError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"Provisioned LENDER account in project={cfg['project_id']} "
        f"(user_id={user.user_id}, email={user.email}, role={user.role})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
