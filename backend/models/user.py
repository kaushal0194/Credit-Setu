"""
CreditSetu User Model – Phase 2
===============================
SQLAlchemy User model definition supporting unique user_id, credentials,
and role-based authorization (END_USER / LENDER).
"""

from datetime import datetime
import uuid
from sqlalchemy import Column, String, DateTime
from db.database import Base


def generate_user_id() -> str:
    """Generates a unique CreditSetu user ID string, e.g. USR_a1b2c3d4e5f6."""
    return f"USR_{uuid.uuid4().hex[:12].upper()}"


class User(Base):
    __tablename__ = "users"

    user_id = Column(String(36), primary_key=True, index=True, default=generate_user_id)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="END_USER")  # END_USER or LENDER
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
