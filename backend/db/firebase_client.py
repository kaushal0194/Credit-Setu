"""
CreditSetu Firebase Admin SDK Client
====================================
Initializes Firebase Admin SDK and Cloud Firestore client for project `creditsetu11`.

Credential resolution:
  1. If GOOGLE_APPLICATION_CREDENTIALS is set to a valid file path (outside Git),
     uses that service account JSON certificate (local development).
  2. Otherwise uses Google Application Default Credentials (ADC), which works
     automatically on Google Cloud Run or with `gcloud auth application-default login`.

Never hardcodes credentials. Never silently falls back to SQLite in production.
"""

import base64
import json
import os
from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1 import Client as FirestoreClient
from dotenv import load_dotenv

load_dotenv()

DEFAULT_PROJECT_ID = "creditsetu11"
DEFAULT_DATABASE_ID = "(default)"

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


def init_firebase_app() -> firebase_admin.App:
    """Initializes and returns the singleton Firebase Admin App."""
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    cfg = get_firebase_config()
    cred_path = cfg["credentials_path"]
    cred_json_raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    options = {"projectId": cfg["project_id"]}

    if cred_json_raw:
        cred = credentials.Certificate(_parse_service_account_json(cred_json_raw))
    elif cred_path:
        if not os.path.isfile(cred_path):
            raise RuntimeError(
                f"GOOGLE_APPLICATION_CREDENTIALS file not found: '{cred_path}'. "
                "Provide a valid service account JSON path outside the Git repository."
            )
        cred = credentials.Certificate(cred_path)
    else:
        cred = credentials.ApplicationDefault()

    return firebase_admin.initialize_app(cred, options=options)


def get_firestore_client() -> FirestoreClient:
    """
    Returns a singleton Cloud Firestore client bound to the configured project
    and database ID.
    """
    global _firestore_client
    if _firestore_client is not None:
        return _firestore_client

    cfg = get_firebase_config()
    app = init_firebase_app()

    # Use database_id if non-default, or pass explicitly when supported
    db_id = cfg["database_id"]
    if db_id and db_id != "(default)":
        _firestore_client = firestore.client(app=app, database_id=db_id)
    else:
        _firestore_client = firestore.client(app=app)

    return _firestore_client
