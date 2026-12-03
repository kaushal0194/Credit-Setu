"""
CreditSetu Cloud Firestore Client
=================================
Initializes Cloud Firestore client directly via `google-cloud-firestore` and
`google-auth` for project `creditsetu11` (without `firebase-admin` / `google-api-python-client`
bundle overhead).

Credential resolution:
  1. If FIREBASE_SERVICE_ACCOUNT_JSON is set (raw JSON or base64-encoded JSON),
     uses `google.oauth2.service_account.Credentials.from_service_account_info`.
  2. Else if GOOGLE_APPLICATION_CREDENTIALS is set to a valid file path (outside Git),
     uses `google.oauth2.service_account.Credentials.from_service_account_file`.
  3. Otherwise uses Google Application Default Credentials (`google.auth.default()`),
     which works automatically on GCP or with `gcloud auth application-default login`.

Never hardcodes credentials. Never logs secrets. Never falls back to SQLite in production.
"""

import base64
import json
import os
from typing import Optional

import google.auth
from dotenv import load_dotenv
from google.cloud import firestore
from google.cloud.firestore_v1 import Client as FirestoreClient
from google.oauth2 import service_account

load_dotenv()

DEFAULT_PROJECT_ID = "creditsetu11"
DEFAULT_DATABASE_ID = "(default)"
FIRESTORE_SCOPES = ("https://www.googleapis.com/auth/datastore",)

_firestore_client: Optional[FirestoreClient] = None


def get_firebase_config() -> dict:
    """Returns validated Firebase / Firestore configuration from environment."""
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", DEFAULT_PROJECT_ID).strip() or DEFAULT_PROJECT_ID
    database_id = os.getenv("FIRESTORE_DATABASE_ID", DEFAULT_DATABASE_ID).strip() or DEFAULT_DATABASE_ID
    cred_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    cred_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    return {
        "project_id": project_id,
        "database_id": database_id,
        "credentials_path": cred_path or None,
        "has_credentials_json": bool(cred_json),
    }


def _parse_service_account_json(raw_value: str) -> dict:
    """Parses raw JSON or base64-encoded service account JSON without logging secrets."""
    try:
        if raw_value.lstrip().startswith("{"):
            return json.loads(raw_value)
        decoded = base64.b64decode(raw_value).decode("utf-8")
        return json.loads(decoded)
    except Exception as exc:
        raise RuntimeError(
            "Invalid FIREBASE_SERVICE_ACCOUNT_JSON value: must be valid JSON or base64-encoded JSON."
        ) from exc


def _resolve_credentials():
    """Resolves Google Cloud credentials for Firestore without exposing secrets."""
    cred_json_raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    cred_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()

    if cred_json_raw:
        info = _parse_service_account_json(cred_json_raw)
        return service_account.Credentials.from_service_account_info(
            info, scopes=FIRESTORE_SCOPES
        )

    if cred_path:
        if not os.path.isfile(cred_path):
            raise RuntimeError(
                f"GOOGLE_APPLICATION_CREDENTIALS file not found: '{cred_path}'. "
                "Provide a valid service account JSON path outside the Git repository."
            )
        return service_account.Credentials.from_service_account_file(
            cred_path, scopes=FIRESTORE_SCOPES
        )

    creds, _ = google.auth.default(scopes=FIRESTORE_SCOPES)
    return creds


def get_firestore_client() -> FirestoreClient:
    """
    Returns a singleton Cloud Firestore client bound to the configured project
    and database ID.
    """
    global _firestore_client
    if _firestore_client is not None:
        return _firestore_client

    cfg = get_firebase_config()
    creds = _resolve_credentials()
    _firestore_client = firestore.Client(
        project=cfg["project_id"],
        database=cfg["database_id"],
        credentials=creds,
    )
    return _firestore_client
