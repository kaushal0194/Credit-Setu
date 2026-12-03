"""
Database package initializer.
Lazy-exports SQLAlchemy/SQLite symbols so Firestore-only production deployments
never import sqlalchemy when loading `db.firebase_client`.
"""

__all__ = ["Base", "engine", "get_db", "SessionLocal"]


def __getattr__(name: str):
    if name in __all__:
        from . import database

        return getattr(database, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
