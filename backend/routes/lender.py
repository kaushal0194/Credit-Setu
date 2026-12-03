"""
CreditSetu Lender API Routes – Phase 9
=======================================
Authenticated API routes for NBFC Lenders to browse applicants, view 360° credit reports,
and submit underwriting review verdicts.
"""

from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from repositories.provider import get_repo
from repositories.models import UserRecord
from routes.auth import require_lender_role
from schemas.lender import (
    ApplicantListItemSchema,
    ApplicantSearchResponseSchema,
    Applicant360ViewSchema,
    UnderwritingVerdictSchema,
    LoanApplicationResponseSchema,
)

from services.feature_engineering import extract_user_features
from services.graph_engine import extract_transaction_graph
from services.ml_engine import predict_user_ml_outputs
from services.score_engine import calculate_credit_health_score
from services.explainability import (
    generate_shap_explanation,
    generate_counterfactual_analysis,
)

router = APIRouter(prefix="/api/v1/lender", tags=["Lender Underwriting Engine"])

GOVERNANCE_DISCLAIMER_TEXT = (
    "DISCLOSURE: CreditSetu Credit Health Score (0-100) is a decision-support metric. "
    "Phase 6 ML outputs, Phase 8 SHAP explanations, and Phase 8 counterfactual analysis describe model behavior and feature sensitivity only. "
    "They do NOT constitute automated loan approvals or rejections. "
    "The Lender remains solely responsible for all underwriting decisions and credit approvals."
)


@router.get(
    "/applicants",
    response_model=ApplicantSearchResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Browse and search END_USER credit applicants",
    description="Requires LENDER role authentication. Allows browsing, searching, and filtering of END_USER applicants.",
)
def list_applicants(
    search: Optional[str] = Query(None, description="Search query matching applicant name, email, or user_id"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by loan application status"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
    current_lender: UserRecord = Depends(require_lender_role),
    db=Depends(get_repo),
):
    """
    Returns list of END_USER applicants with summary transaction count, Credit Health Score, and application status.
    Lenders ONLY.
    """
    users, _total_count = db.list_end_users(search=search, page=page, page_size=page_size)

    applicants_list = []
    for u in users:
        tx_count = db.count_user_transactions(u.user_id)
        score_res = calculate_credit_health_score(db=db, user_id=u.user_id)
        score_val = score_res.get("credit_health_score")

        app_rec = db.get_latest_application_for_applicant(u.user_id)

        app_status = app_rec.status if app_rec else "SUBMITTED"

        if status_filter and status_filter.strip():
            if app_status.upper() != status_filter.strip().upper():
                continue

        applicants_list.append(
            ApplicantListItemSchema(
                user_id=u.user_id,
                full_name=u.full_name,
                email=u.email,
                role=u.role,
                created_at=u.created_at.isoformat() if u.created_at else None,
                transaction_count=tx_count,
                credit_health_score=score_val,
                latest_application_status=app_status,
            )
        )

    return ApplicantSearchResponseSchema(
        total_applicants=len(applicants_list),
        page=page,
        page_size=page_size,
        applicants=applicants_list,
    )


@router.get(
    "/applicants/{applicant_id}",
    response_model=Applicant360ViewSchema,
    status_code=status.HTTP_200_OK,
    summary="Retrieve 360-degree Credit Assessment Report for applicant",
    description="Requires LENDER role. Assembles complete applicant history across Phase 4 to Phase 8.",
)
def get_applicant_360_view(
    applicant_id: str,
    as_of_date: Optional[str] = Query(None, description="Optional cutoff date"),
    current_lender: UserRecord = Depends(require_lender_role),
    db=Depends(get_repo),
):
    """
    Assembles comprehensive 360° view of applicant strictly for authorized LENDER.
    """
    applicant = db.get_user_by_id(applicant_id)
    if not applicant or applicant.role != "END_USER":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Applicant with ID '{applicant_id}' not found.",
        )

    # 1. Fetch Phase 4 Features
    p4_features = extract_user_features(db=db, user_id=applicant_id, as_of_date_str=as_of_date)

    # 2. Fetch Phase 5 Graph Features
    p5_graph = extract_transaction_graph(db=db, user_id=applicant_id, as_of_date_str=as_of_date)

    # 3. Fetch Phase 6 ML Outputs
    p6_ml = predict_user_ml_outputs(db=db, user_id=applicant_id, as_of_date_str=as_of_date)

    # 4. Fetch Phase 7 Credit Health Score
    p7_score = calculate_credit_health_score(db=db, user_id=applicant_id, as_of_date_str=as_of_date)

    # 5. Fetch Phase 8 SHAP Explanations
    p8_shap = generate_shap_explanation(db=db, user_id=applicant_id, as_of_date_str=as_of_date)

    # 6. Fetch Phase 8 Counterfactuals
    p8_cf = generate_counterfactual_analysis(db=db, user_id=applicant_id, as_of_date_str=as_of_date)

    # 7. Transaction Summary
    txs = db.list_user_transactions(applicant_id, ascending=False)
    credit_txs = [t for t in txs if t.transaction_type == "CREDIT"]
    debit_txs = [t for t in txs if t.transaction_type == "DEBIT"]
    tot_credit = sum(float(t.amount) for t in credit_txs)
    tot_debit = sum(float(t.amount) for t in debit_txs)

    tx_summary = {
        "total_transactions": len(txs),
        "credit_count": len(credit_txs),
        "debit_count": len(debit_txs),
        "total_credit_amount": round(tot_credit, 2),
        "total_debit_amount": round(tot_debit, 2),
    }

    # 8. Loan Application Record (Get existing or create default SUBMITTED record if none exists)
    app_rec = db.get_latest_application_for_applicant(applicant_id)

    if not app_rec:
        app_rec = db.create_application(
            applicant_id=applicant_id,
            lender_id=current_lender.user_id,
            status="SUBMITTED",
            requested_amount=Decimal("50000.00"),
            assigned_credit_limit=None,
            underwriter_notes="Application created automatically during Lender assessment review.",
            applicant_name=applicant.full_name,
            applicant_email=applicant.email,
            lender_name=current_lender.full_name,
        )

    return Applicant360ViewSchema(
        user_id=applicant.user_id,
        full_name=applicant.full_name,
        email=applicant.email,
        role=applicant.role,
        created_at=applicant.created_at.isoformat() if applicant.created_at else None,
        transaction_summary=tx_summary,
        behavioral_features=p4_features,
        graph_features=p5_graph,
        ml_outputs=p6_ml,
        credit_health_score=p7_score,
        shap_explanation=p8_shap,
        counterfactual_analysis=p8_cf,
        loan_application=LoanApplicationResponseSchema(**app_rec.to_dict()),
        governance_disclosure=GOVERNANCE_DISCLAIMER_TEXT,
    )


@router.post(
    "/applications/{application_id}/verdict",
    response_model=LoanApplicationResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Submit or update underwriting review verdict for loan application",
    description="Requires LENDER role. Updates loan application review status, assigned credit limit, and underwriter notes.",
)
def submit_underwriting_verdict(
    application_id: str,
    payload: UnderwritingVerdictSchema,
    current_lender: UserRecord = Depends(require_lender_role),
    db=Depends(get_repo),
):
    """
    Updates underwriting verdict for a loan application.
    Requires LENDER role.
    """
    app_rec = db.update_application_verdict(
        application_id=application_id,
        status=payload.status.value,
        lender_id=current_lender.user_id,
        lender_name=current_lender.full_name,
        assigned_credit_limit=payload.assigned_credit_limit,
        underwriter_notes=payload.underwriter_notes,
    )
    if not app_rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Loan application with ID '{application_id}' not found.",
        )

    return app_rec.to_dict()


@router.get(
    "/applications",
    response_model=list[LoanApplicationResponseSchema],
    status_code=status.HTTP_200_OK,
    summary="List all loan applications for lender review",
    description="Requires LENDER role.",
)
def list_applications(
    current_lender: UserRecord = Depends(require_lender_role),
    db=Depends(get_repo),
):
    """
    Returns list of all loan applications stored in system.
    """
    apps = db.list_applications(limit=100)
    return [a.to_dict() for a in apps]
