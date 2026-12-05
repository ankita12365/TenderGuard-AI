"""
Security utilities — Cryptographic JWT Token Engine, Password Hashing & RBAC.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
_raw_secret = (settings.JWT_SECRET_KEY or os.environ.get("JWT_SECRET_KEY", "")).strip()
_is_prod = (settings.ENVIRONMENT or os.environ.get("ENVIRONMENT", "")).lower() == "production"
if not _raw_secret or _raw_secret == "change-me-to-a-random-64-char-hex-string-in-production":
    if _is_prod:
        raise RuntimeError("JWT_SECRET_KEY environment variable must be set to a strong secret in production.")
    import secrets as _secrets_mod
    _raw_secret = _secrets_mod.token_hex(32)
    import logging as _log_mod
    _log_mod.getLogger(__name__).warning(
        "JWT_SECRET_KEY not set — generated ephemeral per-process development secret."
    )
SECRET_KEY = _raw_secret
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 12  # 12 hours
SESSION_COOKIE_NAME = "tg_session"
SESSION_MAX_AGE_SECONDS = ACCESS_TOKEN_EXPIRE_MINUTES * 60

# ---------------------------------------------------------------------------
# Login rate-limiting (in-memory sliding window, per IP)
# ---------------------------------------------------------------------------
import threading as _threading
from collections import defaultdict as _defaultdict

_LOGIN_LOCK = _threading.Lock()
_LOGIN_ATTEMPTS: dict[str, list[float]] = _defaultdict(list)
LOGIN_MAX_ATTEMPTS = 10        # per window
LOGIN_WINDOW_SECONDS = 60 * 15 # 15 minutes


def check_login_rate_limit(ip: str) -> None:
    """Raise 429 if this IP has exceeded LOGIN_MAX_ATTEMPTS in LOGIN_WINDOW_SECONDS."""
    import time as _time
    now = _time.time()
    with _LOGIN_LOCK:
        window = now - LOGIN_WINDOW_SECONDS
        _LOGIN_ATTEMPTS[ip] = [t for t in _LOGIN_ATTEMPTS[ip] if t > window]
        if len(_LOGIN_ATTEMPTS[ip]) >= LOGIN_MAX_ATTEMPTS:
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many login attempts. Try again in {LOGIN_WINDOW_SECONDS // 60} minutes.",
                headers={"Retry-After": str(LOGIN_WINDOW_SECONDS)},
            )
        _LOGIN_ATTEMPTS[ip].append(now)


def clear_login_attempts(ip: str) -> None:
    """Clear rate-limit counter on successful login."""
    with _LOGIN_LOCK:
        _LOGIN_ATTEMPTS.pop(ip, None)

security_scheme = HTTPBearer(auto_error=False)


class TokenPayload(BaseModel):
    sub: str                   # email
    name: str                  # full name
    role: str                  # "admin" | "auditor"
    exp: int                   # expiration epoch timestamp
    iat: int                   # issued at epoch timestamp
    sid: Optional[str] = None  # server-side session ID


# ---------------------------------------------------------------------------
# Cryptographic Password Hashing (PBKDF2-HMAC-SHA256)
# ---------------------------------------------------------------------------
def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password using PBKDF2-HMAC-SHA256 with 100,000 iterations."""
    if salt is None:
        salt = base64.b64encode(os.urandom(16)).decode("utf-8")
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return f"{salt}${base64.b64encode(pwd_hash).decode('utf-8')}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against stored salt$hash."""
    try:
        salt, stored_hash = hashed_password.split("$", 1)
        recalculated = hash_password(plain_password, salt=salt)
        return hmac.compare_digest(recalculated, hashed_password)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Cryptographic JWT Engine (HMAC-SHA256)
# ---------------------------------------------------------------------------
def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(s: str) -> bytes:
    padding = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + padding)


def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Creates a cryptographically signed HMAC-SHA256 JWT."""
    now = int(time.time())
    expire = now + int(expires_delta.total_seconds()) if expires_delta else now + (ACCESS_TOKEN_EXPIRE_MINUTES * 60)

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {**data, "iat": now, "exp": expire}

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    signature_b64 = _b64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{signature_b64}"


def verify_token(token: str) -> Optional[TokenPayload]:
    """Verifies token signature and expiration timestamp."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None

        header_b64, payload_b64, signature_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")

        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(signature_b64)

        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        payload_bytes = _b64url_decode(payload_b64)
        payload_dict = json.loads(payload_bytes.decode("utf-8"))

        now = int(time.time())
        if payload_dict.get("exp", 0) < now:
            return None

        return TokenPayload(**payload_dict)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Cookie Helpers & FastAPI RBAC Dependencies
# ---------------------------------------------------------------------------
def set_session_cookie(response: Response, token: str) -> None:
    """Attach an HttpOnly, SameSite=Lax session cookie to the response."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=_is_prod,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Clear the HttpOnly session cookie."""
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=_is_prod,
        path="/",
    )


def _validate_session_if_present(payload: TokenPayload, db: Session) -> None:
    """Verify server-side session is active (not revoked or expired) when `sid` is present."""
    if not payload.sid:
        return
    from app.models.user_session import UserSession
    sess = db.query(UserSession).filter(UserSession.session_id == payload.sid).first()
    now = datetime.now(timezone.utc)
    if not sess or sess.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    exp = sess.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    last_seen = sess.last_seen_at
    if last_seen is not None:
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if (now - last_seen).total_seconds() >= 60:
            sess.last_seen_at = now
            db.commit()


async def get_optional_current_user(
    request: Request,
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> Optional[TokenPayload]:
    """Extract and validate JWT from Bearer header or HttpOnly session cookie, returning None if absent/invalid."""
    raw_token = auth.credentials if (auth and auth.credentials) else request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        return None
    payload = verify_token(raw_token)
    if not payload:
        return None
    try:
        _validate_session_if_present(payload, db)
    except HTTPException:
        return None
    return payload


async def get_current_user(
    request: Request,
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> TokenPayload:
    """Dependency extracting and validating JWT from Bearer header or HttpOnly session cookie."""
    raw_token = auth.credentials if (auth and auth.credentials) else request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required or session expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_token(raw_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _validate_session_if_present(payload, db)
    return payload


async def require_admin(
    user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """RBAC Guard requiring Admin role."""
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative privileges required for this operation.",
        )
    return user


async def require_auditor(
    user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """RBAC Guard requiring at least Auditor role."""
    if user.role not in ("admin", "auditor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Auditor authorization required.",
        )
    return user
