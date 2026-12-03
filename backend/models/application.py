"""
CreditSetu Loan Application & Underwriting Review Model – Phase 9
===================================================================
SQLAlchemy model representing loan applications and lender underwriting reviews.
"""

from datetime import datetime
from decimal import Decimal
import uuid
from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from db.database import Base


def generate_application_id() -> str:
    """Generates a unique application ID string, e.g. APP_a1b2c3d4e5f6."""
    return f"APP_{uuid.uuid4().hex[:12].upper()}"


class LoanApplication(Base):
    __tablename__ = "loan_applications"

    application_id = Column(String(36), primary_key=True, index=True, default=generate_application_id)
    applicant_id = Column(String(36), ForeignKey("users.user_id"), nullable=False, index=True)
    lender_id = Column(String(36), ForeignKey("users.user_id"), nullable=True, index=True)
    status = Column(String(50), nullable=False, default="SUBMITTED")  # SUBMITTED, UNDER_REVIEW, APPROVED, REJECTED, INFO_REQUIRED
    requested_amount = Column(Numeric(12, 2, asdecimal=True), nullable=False, default=0.00)
    assigned_credit_limit = Column(Numeric(12, 2, asdecimal=True), nullable=True)
    underwriter_notes = Column(String(1000), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    applicant = relationship("User", foreign_keys=[applicant_id], backref="loan_applications")
    lender = relationship("User", foreign_keys=[lender_id], backref="processed_reviews")

    def to_dict(self):
        return {
            "application_id": self.application_id,
            "applicant_id": self.applicant_id,
            "applicant_name": self.applicant.full_name if self.applicant else None,
            "applicant_email": self.applicant.email if self.applicant else None,
            "lender_id": self.lender_id,
            "lender_name": self.lender.full_name if self.lender else None,
            "status": self.status,
            "requested_amount": float(self.requested_amount) if isinstance(self.requested_amount, Decimal) else self.requested_amount,
            "assigned_credit_limit": float(self.assigned_credit_limit) if isinstance(self.assigned_credit_limit, Decimal) else self.assigned_credit_limit,
            "underwriter_notes": self.underwriter_notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
