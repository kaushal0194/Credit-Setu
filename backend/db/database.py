"""
CreditSetu Database Module – Phase 2
====================================
Configures SQLite database connection using SQLAlchemy.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Database URL – SQLite stored locally inside backend directory (or SQLITE_DB_PATH override for tests)
DB_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.normpath(os.path.join(DB_DIR, "..", "creditsetu.db"))
DB_PATH = os.getenv("SQLITE_DB_PATH", DEFAULT_DB_PATH).strip() or DEFAULT_DB_PATH
SQLALCHEMY_DATABASE_URL = f"sqlite:///{os.path.normpath(DB_PATH)}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},  # Required for SQLite in async FastAPI
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """
    FastAPI Dependency that provides a transactional database session per request.
    Closes session automatically upon request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
