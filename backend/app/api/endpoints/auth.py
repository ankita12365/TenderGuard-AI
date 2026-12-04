"""
Authentication Endpoints — TenderGuard AI.
Provides JWT issuance, credential verification, and user profile checks.
"""
from __future__ import annotations

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from app.core.security import (
    create_access_token,
    get_current_user,
    TokenPayload,
    verify_password,
    hash_password,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# ---------------------------------------------------------------------------
# Seeded Accounts (can be extended to DB-backed users table)
# ---------------------------------------------------------------------------
# Pre-computed salt$hash for admin123 and audit123
_ACCOUNTS = {
    "admin@tenderguard.gov": {
        "id": "u-001",
        "name": "System Administrator",
        "role": "admin",
        "password_hash": hash_password("admin123", salt="tenderguardadmin"),
    },
    "auditor@tenderguard.gov": {
        "id": "u-002",
        "name": "Senior Auditor",
        "role": "auditor",
        "password_hash": hash_password("audit123", salt="tenderguardaudit"),
    },
}


class LoginRequest(BaseModel):
    email: str
    password: str


class UserProfile(BaseModel):
    id: str
    name: str
    email: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 43200  # 12 hours in seconds
    user: UserProfile


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest):
    """
    Authenticate with email & password and receive a cryptographically signed JWT.
    """
    email_clean = payload.email.strip().lower()
    account = _ACCOUNTS.get(email_clean)

    if not account or not verify_password(payload.password, account["password_hash"]):
        logger.warning("Failed login attempt for user: %s", email_clean)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Issue JWT token
    token_data = {
        "sub": email_clean,
        "name": account["name"],
        "role": account["role"],
    }
    token = create_access_token(token_data)

    logger.info("User logged in successfully: %s (role: %s)", email_clean, account["role"])

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        user=UserProfile(
            id=account["id"],
            name=account["name"],
            email=email_clean,
            role=account["role"],
        ),
    )


@router.get("/me", response_model=UserProfile)
async def get_me(user: TokenPayload = Depends(get_current_user)):
    """
    Returns the authenticated user's profile from JWT token claims.
    """
    account = _ACCOUNTS.get(user.sub, {
        "id": "u-custom",
        "name": user.name,
        "role": user.role,
    })
    return UserProfile(
        id=account["id"],
        name=user.name,
        email=user.sub,
        role=user.role,
    )
