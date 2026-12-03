"""
CreditSetu Lender Schemas – Phase 9
====================================
Pydantic schemas for lender applicant browsing, 360-degree applicant view,
and underwriting review workflow.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class ApplicationStatusEnum(str, Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INFO_REQUIRED = "INFO_REQUIRED"


class ApplicantListItemSchema(BaseModel):
    user_id: str
    full_name: str
    email: str
    role: str
    created_at: Optional[str] = None
    transaction_count: int = 0
    credit_health_score: Optional[float] = None
    latest_application_status: Optional[str] = "SUBMITTED"


class ApplicantSearchResponseSchema(BaseModel):
    total_applicants: int
    page: int
    page_size: int
    applicants: List[ApplicantListItemSchema]


class UnderwritingVerdictSchema(BaseModel):
    status: ApplicationStatusEnum
    assigned_credit_limit: Optional[float] = Field(None, ge=0.0, description="Optional credit limit assigned by lender")
    underwriter_notes: Optional[str] = Field(None, max_length=1000, description="Optional underwriter review notes")


class LoanApplicationResponseSchema(BaseModel):
    application_id: str
    applicant_id: str
    applicant_name: Optional[str] = None
    applicant_email: Optional[str] = None
    lender_id: Optional[str] = None
    lender_name: Optional[str] = None
    status: str
    requested_amount: float
    assigned_credit_limit: Optional[float] = None
    underwriter_notes: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class Applicant360ViewSchema(BaseModel):
    user_id: str
    full_name: str
    email: str
    role: str
    created_at: Optional[str] = None
    
    # Financial Transaction Summary
    transaction_summary: Dict[str, Any]
    
    # Phase 4 Deterministic Behavioral Features
    behavioral_features: Dict[str, Any]
    
    # Phase 5 Deterministic Graph Features
    graph_features: Dict[str, Any]
    
    # Phase 6 Raw ML Model Outputs
    ml_outputs: Dict[str, Any]
    
    # Phase 7 Credit Health Score (0-100)
    credit_health_score: Dict[str, Any]
    
    # Phase 8 SHAP Explainability
    shap_explanation: Dict[str, Any]
    
    # Phase 8 Counterfactual Sensitivity Analysis
    counterfactual_analysis: Dict[str, Any]
    
    # Phase 9 Lender Review State
    loan_application: Optional[LoanApplicationResponseSchema] = None
    
    # Governance Disclaimers
    governance_disclosure: str
