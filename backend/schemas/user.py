"""
CreditSetu User Schemas – Phase 2
=================================
Pydantic schemas for user registration, authentication, and profile responses.
"""

from enum import Enum
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator


class UserRole(str, Enum):
    END_USER = "END_USER"
    LENDER = "LENDER"


class UserRegisterSchema(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)
    role: UserRole = UserRole.END_USER

    @field_validator("role")
    @classmethod
    def enforce_end_user_only(cls, v: UserRole) -> UserRole:
        if v != UserRole.END_USER:
            raise ValueError(
                "Public registration is restricted to END_USER accounts. "
                "LENDER accounts must be provisioned by an administrator."
            )
        return v


class UserLoginSchema(BaseModel):
    email: EmailStr
    password: str


class UserResponseSchema(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: UserRole
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponseSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponseSchema
