"""
CreditSetu Transaction Model – Phase 3 (Updated for Monetary Precision & Global Uniqueness)
=============================================================================================
SQLAlchemy model representing ingested bank/UPI financial transactions.

Engineering Decisions:
  1. `transaction_id`: Globally unique Primary Key across the entire system.
  2. Monetary Precision: `amount` and `balance_after_transaction` use `Numeric(12, 2)` / `Decimal`
     to avoid floating point rounding inaccuracies in financial data persistence.
"""

from datetime import datetime
from decimal import Decimal
from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from db.database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    transaction_id = Column(String(64), primary_key=True, index=True)
    user_id = Column(String(36), ForeignKey("users.user_id"), nullable=False, index=True)
    transaction_date = Column(DateTime, nullable=False, index=True)
    transaction_type = Column(String(20), nullable=False)  # CREDIT or DEBIT
    amount = Column(Numeric(12, 2, asdecimal=True), nullable=False)
    description = Column(String(255), nullable=True)
    balance_after_transaction = Column(Numeric(12, 2, asdecimal=True), nullable=True)
    source = Column(String(50), nullable=False, default="CSV_UPLOAD")  # CSV_UPLOAD or MOCK_ACCOUNT_AGGREGATOR
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationship to User
    user = relationship("User", backref="transactions")

    def to_dict(self):
        return {
            "transaction_id": self.transaction_id,
            "user_id": self.user_id,
            "transaction_date": self.transaction_date.isoformat() if self.transaction_date else None,
            "transaction_type": self.transaction_type,
            "amount": float(self.amount) if isinstance(self.amount, Decimal) else self.amount,
            "description": self.description,
            "balance_after_transaction": float(self.balance_after_transaction) if isinstance(self.balance_after_transaction, Decimal) else self.balance_after_transaction,
            "source": self.source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
