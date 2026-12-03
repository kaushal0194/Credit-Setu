"""
CreditSetu Repository Dependency Provider
=========================================
Provides the active repository to FastAPI routes.
In production (ENVIRONMENT=production) or by default, uses FirestoreRepository exclusively
and NEVER silently falls back to SQLite.
"""

import os
from typing import Any, Generator

from fastapi import Request


def get_repo(request: Request = None) -> Generator[Any, None, None]:
    """
    FastAPI dependency yielding the configured database repository.
    Production mode strictly enforces Cloud Firestore.
    """
    env = os.getenv("ENVIRONMENT", "development").strip().lower()
    backend = os.getenv("DATABASE_BACKEND", "firestore").strip().lower()

    if env == "production" and backend != "firestore":
        raise RuntimeError(
            "CONFIGURATION ERROR: SQLite fallback is prohibited when ENVIRONMENT=production. "
            "Set DATABASE_BACKEND=firestore."
        )

    # Support existing Phase 2-8 test suites that override `db.database.get_db`
    if env != "production" and request is not None and request.app.dependency_overrides:
        from db.database import get_db

        override_fn = request.app.dependency_overrides.get(get_db)
        if override_fn is not None:
            from repositories.sqlite_repo import SQLiteRepository

            gen = override_fn()
            db_session = next(gen)
            try:
                yield SQLiteRepository(db_session)
            finally:
                try:
                    next(gen)
                except StopIteration:
                    pass
            return

    if backend == "sqlite":
        from db.database import SessionLocal
        from repositories.sqlite_repo import SQLiteRepository

        db = SessionLocal()
        try:
            yield SQLiteRepository(db)
        finally:
            db.close()
        return

    from db.firebase_client import get_firestore_client
    from repositories.firestore_repo import FirestoreRepository

    client = get_firestore_client()
    yield FirestoreRepository(client)
