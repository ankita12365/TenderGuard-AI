"""
Authentication & User Management Endpoints — TenderGuard AI.
Database-backed users with PBKDF2-HMAC-SHA256 hashing, HMAC-SHA256 JWTs, and rate limiting.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    SESSION_MAX_AGE_SECONDS,
    TokenPayload,
    check_login_rate_limit,
    clear_login_attempts,
    clear_session_cookie,
    create_access_token,
    get_current_user,
    get_optional_current_user,
    hash_password,
    require_admin,
    set_session_cookie,
    verify_password,
)
from app.models.activity_log import ActivityLog
from app.models.user import User
from app.models.user_session import UserSession

logger = logging.getLogger(__name__)
router = APIRouter()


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
    expires_in: int = SESSION_MAX_AGE_SECONDS
    session_id: Optional[str] = None
    user: UserProfile


class SessionInfo(BaseModel):
    session_id: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    is_current: bool = False


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class UserCreateRequest(BaseModel):
    email: str
    name: str
    password: str
    role: str = "admin"


def ensure_default_user(db: Session) -> None:
    """
    Seed the initial unified user from configuration if the `users` table is empty.
    Never seeds if any user already exists.
    
    Security: In production, requires explicit environment variables for credentials.
    """
    if db.query(User).count() > 0:
        return
    
    # Security check: prevent using empty or default credentials in production
    is_prod = settings.ENVIRONMENT.lower() == "production"
    
    if is_prod:
        if not settings.DEFAULT_USER_EMAIL or not settings.DEFAULT_USER_PASSWORD:
            raise RuntimeError(
                "SECURITY: Cannot initialize default user in production without "
                "explicit DEFAULT_USER_EMAIL and DEFAULT_USER_PASSWORD environment variables."
            )
        if settings.DEFAULT_USER_PASSWORD in ("demo123", "password", "admin", "admin123", "changeme"):
            raise RuntimeError(
                "SECURITY: Cannot use weak or default password in production. "
                "Set a strong DEFAULT_USER_PASSWORD environment variable (20+ characters)."
            )
        if len(settings.DEFAULT_USER_PASSWORD) < 12:
            raise RuntimeError(
                "SECURITY: Production default user password must be at least 12 characters. "
                f"Current length: {len(settings.DEFAULT_USER_PASSWORD)}"
            )
    
    email = settings.DEFAULT_USER_EMAIL.strip().lower()
    if not email:
        logger.warning("No DEFAULT_USER_EMAIL set - skipping user initialization")
        return
        
    user = User(
        email=email,
        name=settings.DEFAULT_USER_NAME or "System Administrator",
        role="admin",
        password_hash=hash_password(settings.DEFAULT_USER_PASSWORD),
        is_active=True,
    )
    db.add(user)
    db.commit()
    logger.info("Initialized default database user: %s", email)


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    """
    Authenticate against the database `users` table, create a tracked server session,
    issue a signed JWT, and set an HttpOnly SameSite=Lax session cookie.
    Rate-limited: max 10 attempts per 15 minutes per IP.
    """
    ensure_default_user(db)

    client_ip = request.client.host if request.client else "unknown"
    check_login_rate_limit(client_ip)

    email_clean = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()

    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        logger.warning("Failed login attempt for user: %s from IP: %s", email_clean, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    clear_login_attempts(client_ip)
    now = datetime.now(timezone.utc)
    session_id = uuid.uuid4().hex
    user_agent = (request.headers.get("user-agent") or "")[:512] or None

    db.add(UserSession(
        session_id=session_id,
        user_id=user.id,
        user_email=user.email,
        ip_address=client_ip,
        user_agent=user_agent,
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(seconds=SESSION_MAX_AGE_SECONDS),
    ))
    user.last_login_at = now
    db.add(ActivityLog(
        actor=user.email,
        action="user_login",
        category="auth",
        detail=f'{{"ip": "{client_ip}", "session_id": "{session_id}"}}',
        ip_address=client_ip,
    ))
    db.commit()

    token = create_access_token({
        "sub": user.email,
        "name": user.name,
        "role": user.role,
        "sid": session_id,
    })
    set_session_cookie(response, token)

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in=SESSION_MAX_AGE_SECONDS,
        session_id=session_id,
        user=UserProfile(
            id=f"u-{user.id}",
            name=user.name,
            email=user.email,
            role=user.role,
        ),
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    current: Optional[TokenPayload] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the current server-side session (if active) and clear the HttpOnly session cookie."""
    now = datetime.now(timezone.utc)
    if current and current.sid:
        sess = db.query(UserSession).filter(UserSession.session_id == current.sid).first()
        if sess and sess.revoked_at is None:
            sess.revoked_at = now
            client_ip = request.client.host if request.client else "unknown"
            db.add(ActivityLog(
                actor=current.sub,
                action="user_logout",
                category="auth",
                detail=f'{{"session_id": "{current.sid}"}}',
                ip_address=client_ip,
            ))
            db.commit()
    clear_session_cookie(response)
    return {"ok": True, "message": "Signed out and session cookie cleared."}


@router.get("/sessions", response_model=list[SessionInfo])
def list_sessions(
    current: TokenPayload = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all active (unrevoked, unexpired) sessions for the authenticated user."""
    now = datetime.now(timezone.utc)
    rows = (
        db.query(UserSession)
        .filter(
            UserSession.user_email == current.sub,
            UserSession.revoked_at.is_(None),
        )
        .order_by(UserSession.last_seen_at.desc())
        .all()
    )
    active: list[SessionInfo] = []
    for s in rows:
        exp = s.expires_at if s.expires_at.tzinfo else s.expires_at.replace(tzinfo=timezone.utc)
        if exp <= now:
            continue
        active.append(SessionInfo(
            session_id=s.session_id,
            ip_address=s.ip_address,
            user_agent=s.user_agent,
            created_at=s.created_at,
            last_seen_at=s.last_seen_at,
            expires_at=s.expires_at,
            is_current=(s.session_id == current.sid),
        ))
    return active


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: str,
    response: Response,
    current: TokenPayload = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke a specific session belonging to the authenticated user."""
    sess = (
        db.query(UserSession)
        .filter(UserSession.session_id == session_id, UserSession.user_email == current.sub)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")
    if sess.revoked_at is None:
        sess.revoked_at = datetime.now(timezone.utc)
        db.add(ActivityLog(
            actor=current.sub,
            action="session_revoked",
            category="auth",
            detail=f'{{"session_id": "{session_id}"}}',
        ))
        db.commit()
    if current.sid == session_id:
        clear_session_cookie(response)
    return {"ok": True, "session_id": session_id}


@router.post("/logout-all")
def logout_all_sessions(
    response: Response,
    current: TokenPayload = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke all active sessions for the authenticated user and clear the session cookie."""
    now = datetime.now(timezone.utc)
    active_rows = (
        db.query(UserSession)
        .filter(UserSession.user_email == current.sub, UserSession.revoked_at.is_(None))
        .all()
    )
    for sess in active_rows:
        sess.revoked_at = now
    db.add(ActivityLog(
        actor=current.sub,
        action="user_logout_all",
        category="auth",
        detail=f'{{"revoked_count": {len(active_rows)}}}',
    ))
    db.commit()
    clear_session_cookie(response)
    return {"ok": True, "revoked_count": len(active_rows)}


@router.get("/me", response_model=UserProfile)
def get_me(
    current: TokenPayload = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the authenticated user's profile from the database."""
    user = db.query(User).filter(User.email == current.sub).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or missing.")
    return UserProfile(
        id=f"u-{user.id}",
        name=user.name,
        email=user.email,
        role=user.role,
    )


@router.post("/change-password")
def change_password(
    request: Request,
    response: Response,
    payload: ChangePasswordRequest,
    current: TokenPayload = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update the authenticated user's password.
    Security: Revokes ALL other sessions except the current one after password change.
    """
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=422, detail="New password must be at least 6 characters.")
    
    # Recommend stronger passwords in production
    is_prod = settings.ENVIRONMENT.lower() == "production"
    if is_prod and len(payload.new_password) < 12:
        raise HTTPException(
            status_code=422, 
            detail="Production environments require passwords of at least 12 characters."
        )
    
    user = db.query(User).filter(User.email == current.sub).first()
    if not user or not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password is incorrect.")
    
    # Update password
    user.password_hash = hash_password(payload.new_password)
    
    # Security: Revoke all OTHER sessions (keep current session active)
    now = datetime.now(timezone.utc)
    revoked_count = 0
    other_sessions = (
        db.query(UserSession)
        .filter(
            UserSession.user_email == user.email,
            UserSession.revoked_at.is_(None),
            UserSession.session_id != (current.sid or "")
        )
        .all()
    )
    
    for sess in other_sessions:
        sess.revoked_at = now
        revoked_count += 1
    
    client_ip = request.client.host if request.client else "unknown"
    db.add(ActivityLog(
        actor=user.email, 
        action="password_changed", 
        category="auth", 
        detail=f'{{"revoked_sessions": {revoked_count}, "ip": "{client_ip}"}}'
    ))
    db.commit()
    
    return {
        "ok": True, 
        "message": "Password updated successfully. All other sessions have been revoked.",
        "revoked_sessions": revoked_count
    }


@router.get("/users", response_model=list[UserProfile])
def list_users(
    current: TokenPayload = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List registered platform users (admin only)."""
    ensure_default_user(db)
    rows = db.query(User).order_by(User.id.asc()).all()
    return [UserProfile(id=f"u-{u.id}", name=u.name, email=u.email, role=u.role) for u in rows]


@router.post("/users", response_model=UserProfile, status_code=201)
def create_user(
    payload: UserCreateRequest,
    current: TokenPayload = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Create a new platform user (admin only)."""
    email_clean = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_clean).first():
        raise HTTPException(status_code=409, detail="Email already registered.")
    if len(payload.password) < 6:
        raise HTTPException(status_code=422, detail="Password must be at least 6 characters.")
    if payload.role not in ("admin", "auditor"):
        raise HTTPException(status_code=422, detail="Role must be 'admin' or 'auditor'.")
    u = User(
        email=email_clean,
        name=payload.name.strip() or email_clean,
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(u)
    db.add(ActivityLog(actor=current.sub, action="user_created", category="auth", detail=f'{{"created": "{email_clean}"}}'))
    db.commit()
    db.refresh(u)
    return UserProfile(id=f"u-{u.id}", name=u.name, email=u.email, role=u.role)
