"""
TenderGuard AI — FastAPI application entry point.
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from alembic.config import Config as AlembicConfig
from alembic import command as alembic_command

from app.core.config import settings
from app.api.routes import api_router

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Run Alembic migrations on startup so the container is always up-to-date.
# This is safe to call multiple times; Alembic is idempotent.
# ---------------------------------------------------------------------------
def _run_migrations() -> None:
    try:
        alembic_cfg = AlembicConfig("alembic.ini")
        alembic_command.upgrade(alembic_cfg, "head")
        logger.info("Alembic migrations applied successfully.")
    except Exception as exc:
        logger.warning("Alembic migration step failed (may be expected on first run): %s", exc)


_run_migrations()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Government Tender Intelligence & Corruption Risk Detection System. "
        "Mid-semester prototype — ML/NLP pipeline stubs in place."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Structured JSON Logging, Rate Limiting & Security Headers
# ---------------------------------------------------------------------------
import time
import json
from collections import defaultdict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

# In-memory sliding window rate limiter
RATE_LIMIT_STORE: dict[str, list[float]] = defaultdict(list)
AUTH_RATE_LIMIT_STORE: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_MAX_REQUESTS = 180       # per minute for general API
AUTH_RATE_LIMIT_MAX = 15            # per minute for login attempts (anti brute-force)
RATE_LIMIT_WINDOW_SECONDS = 60


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Enforces essential web and transport security headers."""
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "127.0.0.1"
        # Exempt health check and local docs from rate limiting
        if request.url.path in ("/api/v1/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        now = time.time()

        # Strict rate limit for auth login endpoint (anti brute-force)
        if request.url.path == "/api/v1/auth/login" and request.method == "POST":
            auth_timestamps = [t for t in AUTH_RATE_LIMIT_STORE[client_ip] if now - t < RATE_LIMIT_WINDOW_SECONDS]
            AUTH_RATE_LIMIT_STORE[client_ip] = auth_timestamps
            if len(auth_timestamps) >= AUTH_RATE_LIMIT_MAX:
                return Response(
                    content=json.dumps({"detail": "Too many login attempts. Please wait 60 seconds before trying again."}),
                    status_code=429,
                    media_type="application/json",
                )
            AUTH_RATE_LIMIT_STORE[client_ip].append(now)

        # General API rate limiting
        timestamps = [t for t in RATE_LIMIT_STORE[client_ip] if now - t < RATE_LIMIT_WINDOW_SECONDS]
        RATE_LIMIT_STORE[client_ip] = timestamps

        if len(timestamps) >= RATE_LIMIT_MAX_REQUESTS:
            return Response(
                content=json.dumps({"detail": "Rate limit exceeded (180 req/min). Please slow down."}),
                status_code=429,
                media_type="application/json",
            )

        RATE_LIMIT_STORE[client_ip].append(now)
        return await call_next(request)


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        response = await call_next(request)
        duration_ms = round((time.time() - start_time) * 1000, 2)

        # Log structured JSON for API calls (sanitizing tokens/passwords)
        if request.url.path.startswith("/api/"):
            log_record = {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "unknown",
            }
            logger.info(json.dumps(log_record))

        return response


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(StructuredLoggingMiddleware)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(api_router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Root redirect for convenience
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }
