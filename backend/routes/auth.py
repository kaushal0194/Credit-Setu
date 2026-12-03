"""
CreditSetu Authentication Routes – Phase 2
===========================================
Endpoints for user registration, login, and authenticated user profile retrieval.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from repositories.provider import get_repo
from repositories.models import DuplicateRecordError, UserRecord
from schemas.user import (
    UserRegisterSchema,
    UserLoginSchema,
    UserResponseSchema,
    TokenResponseSchema,
    UserRole,
)
from core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
security_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_bearer),
    db=Depends(get_repo),
) -> UserRecord:
    """
    FastAPI dependency to extract and validate the JWT Bearer token from the Request header.
    Returns the authenticated User database object if valid, raises HTTP 401 if invalid/missing.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload["sub"]
    user = db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User associated with token not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_lender_role(current_user: UserRecord = Depends(get_current_user)) -> UserRecord:
    """
    FastAPI dependency enforcing LENDER role authorization.
    Allows access only if authenticated user's role is 'LENDER'.
    Raises HTTP 403 FORBIDDEN if user is END_USER or any non-lender role.
    """
    if current_user.role != "LENDER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Lender privileges required.",
        )
    return current_user


@router.post(

    "/register",
    response_model=UserResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new CreditSetu user",
)
def register_user(user_in: UserRegisterSchema, db=Depends(get_repo)):
    """
    Registers a new END_USER account.
    Public registration is strictly restricted to END_USER; LENDER accounts
    must be provisioned via the administrative CLI script.
    """
    if user_in.role != UserRole.END_USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is restricted to END_USER accounts.",
        )

    try:
        new_user = db.create_user(
            email=user_in.email.lower(),
            full_name=user_in.full_name,
            hashed_password=hash_password(user_in.password),
            role=UserRole.END_USER.value,
        )
    except DuplicateRecordError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered",
        )

    return new_user


@router.post(
    "/login",
    response_model=TokenResponseSchema,
    summary="Authenticate user and return JWT token",
)
def login_user(credentials: UserLoginSchema, db=Depends(get_repo)):
    """
    Authenticates user with email and password.
    Returns JWT access token upon successful credentials verification.
    """
    user = db.get_user_by_email(credentials.email.lower())
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access_token = create_access_token(
        data={"sub": user.user_id, "role": user.role, "email": user.email}
    )

    return TokenResponseSchema(access_token=access_token, token_type="bearer", user=user)


@router.get(
    "/me",
    response_model=UserResponseSchema,
    summary="Get authenticated user profile",
)
def get_user_profile(current_user: UserRecord = Depends(get_current_user)):
    """
    Returns the user profile of the currently authenticated request session.
    Protected endpoint.
    """
    return current_user
