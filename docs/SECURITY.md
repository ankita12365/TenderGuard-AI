# TenderGuard AI - Security Guide

## Table of Contents
1. [Production Deployment Checklist](#production-deployment-checklist)
2. [Authentication & Authorization](#authentication--authorization)
3. [Environment Configuration](#environment-configuration)
4. [Rate Limiting & Resource Controls](#rate-limiting--resource-controls)
5. [Audit Trail & Logging](#audit-trail--logging)
6. [Input Validation](#input-validation)
7. [Security Testing](#security-testing)
8. [Incident Response](#incident-response)

---

## Production Deployment Checklist

### Critical Security Requirements

Before deploying TenderGuard AI to production, complete ALL items in this checklist:

#### ✅ Authentication & Credentials
- [ ] Generate strong JWT_SECRET_KEY (64+ hex characters)
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- [ ] Set unique DEFAULT_USER_PASSWORD (20+ characters, mixed case, numbers, symbols)
- [ ] Never use default passwords: `demo123`, `admin`, `password`, `changeme`
- [ ] Remove any hardcoded credentials from source code
- [ ] Store credentials in environment variables or secure secret management system

#### ✅ Environment Settings
- [ ] Set `ENVIRONMENT=production`
- [ ] Set `DEBUG=false`
- [ ] Set `DEMO_MODE=false` (or remove entirely)
- [ ] Verify DEMO_MODE is NEVER true in production

#### ✅ Database Security
- [ ] Use strong database password (not `tenderguard`)
- [ ] Restrict database network access (not publicly accessible)
- [ ] Enable database connection encryption (SSL/TLS)
- [ ] Configure regular automated backups
- [ ] Test database restore procedures

#### ✅ Network & Transport Security
- [ ] Enable HTTPS/TLS for all communication
- [ ] Set `ALLOWED_ORIGINS` to exact production frontend URL(s) only
- [ ] Configure firewall rules (block unnecessary ports)
- [ ] Use Content Security Policy (CSP) headers
- [ ] Enable HTTP Strict Transport Security (HSTS)

#### ✅ Monitoring & Logging
- [ ] Set up centralized logging (ELK, CloudWatch, etc.)
- [ ] Configure alerting for failed login attempts
- [ ] Monitor rate limit violations
- [ ] Set up audit log review schedule
- [ ] Configure error tracking (Sentry, Rollbar, etc.)

#### ✅ Access Control
- [ ] Review all user accounts (remove test/demo accounts)
- [ ] Implement principle of least privilege
- [ ] Regular access review schedule
- [ ] Documented user offboarding procedure

#### ✅ Testing
- [ ] Run authorization failure tests
- [ ] Test malformed input handling
- [ ] Verify rate limiting is working
- [ ] Test session revocation
- [ ] Penetration testing completed

---

## Authentication & Authorization

### Authentication Flow

TenderGuard AI uses database-backed authentication with:
- **Password Hashing**: PBKDF2-HMAC-SHA256 with 100,000 iterations
- **JWT Tokens**: HMAC-SHA256 signed tokens with 12-hour expiration
- **Session Tracking**: Server-side session validation with revocation support
- **HttpOnly Cookies**: Secure, SameSite=Lax cookies for web clients

### Authorization Levels

#### 1. Public Endpoints (No Authentication Required)
- `GET /api/v1/health` - System health check
- `POST /api/v1/auth/login` - User authentication

#### 2. Authenticated Endpoints (Any Logged-In User)
Most read operations require authentication:
- Dashboard and analytics
- Tender viewing
- Vendor profiles
- Risk assessments
- Collusion network visualization

#### 3. Admin-Only Endpoints
Destructive or sensitive operations require admin role:
- `POST /api/v1/auth/users` - Create new users
- `POST /api/v1/ingest/*` - Data import operations
- `POST /api/v1/audit/simulate-tamper` - Audit chain tampering (DEMO_MODE only)
- `POST /api/v1/audit/repair` - Audit chain repair (DEMO_MODE only)

### Session Management

#### Session Lifecycle
1. Login creates server-side session with unique ID
2. Session tracked in `user_sessions` table
3. JWT includes session ID (`sid`) claim
4. Every request validates session not revoked/expired
5. Session activity updates `last_seen_at` timestamp

#### Session Revocation
Sessions are automatically revoked on:
- **Password Change**: All OTHER sessions revoked (current session remains active)
- **Explicit Logout**: Current session revoked
- **Logout All**: All user sessions revoked
- **Individual Session Revocation**: Via session management UI

#### Implementation Example
```python
# User changes password
POST /api/v1/auth/change-password
{
  "current_password": "oldpass",
  "new_password": "newstrongpass123"
}

# Response includes revocation count
{
  "ok": true,
  "message": "Password updated successfully. All other sessions have been revoked.",
  "revoked_sessions": 3
}
```

---

## Environment Configuration

### Required Environment Variables

#### Production Deployment
```bash
# Application
ENVIRONMENT=production
DEBUG=false
APP_NAME=TenderGuard AI
APP_VERSION=0.2.0

# Security - REQUIRED
JWT_SECRET_KEY=<64-character-hex-string>
DEFAULT_USER_EMAIL=admin@your-organization.gov
DEFAULT_USER_NAME=System Administrator
DEFAULT_USER_PASSWORD=<strong-20+-character-password>

# Demo Mode - MUST be false in production
DEMO_MODE=false

# Database
DATABASE_URL=postgresql://dbuser:strongpassword@dbhost:5432/tenderguard

# CORS - Exact production URLs only
ALLOWED_ORIGINS=https://tenderguard.your-organization.gov

# Rate Limiting
ENABLE_RATE_LIMITING=true
MAX_UPLOAD_SIZE_MB=50
API_RATE_LIMIT_PER_MINUTE=60
```

#### Development Environment
```bash
ENVIRONMENT=development
DEBUG=true
DEMO_MODE=true  # Enable for testing destructive operations
JWT_SECRET_KEY=dev-only-secret-key-generate-new-for-prod
DEFAULT_USER_EMAIL=dev@localhost
DEFAULT_USER_PASSWORD=dev123
```

### DEMO_MODE Flag

**Purpose**: Controls access to destructive operations that should NEVER run in production.

**Protected Operations**:
- `POST /api/v1/audit/simulate-tamper` - Simulate audit log tampering
- `POST /api/v1/audit/repair` - Repair audit chain (modifies historical records)
- Future: Quarantine bulk deletion, data reset operations

**Validation**:
```python
from app.core.config import settings

if not settings.DEMO_MODE:
    raise HTTPException(
        status_code=403,
        detail="Operation only available in demo mode"
    )
```

**Security Note**: Even with `DEMO_MODE=true`, operations still require admin authentication.

---

## Rate Limiting & Resource Controls

### Request Rate Limits

#### General API
- **Limit**: 180 requests per minute per IP
- **Window**: 60 seconds sliding window
- **Response**: HTTP 429 with Retry-After header

#### Authentication Endpoints
- **Limit**: 15 requests per minute per IP
- **Window**: 60 seconds sliding window
- **Purpose**: Anti-brute-force protection
- **Additional**: 10 failed attempts per 15 minutes (application-level)

#### Implementation
Rate limiting is enforced via `RateLimitMiddleware` in `app/main.py`:

```python
class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Strict limit for auth endpoints
        if request.url.path == "/api/v1/auth/login":
            # 15 req/min for login
            if exceeded:
                return Response(status_code=429, ...)
        
        # General API: 180 req/min
        if exceeded:
            return Response(status_code=429, ...)
        
        return await call_next(request)
```

### Upload Size Limits

#### File Uploads
- **Maximum Size**: 50 MB (configurable via `MAX_UPLOAD_SIZE_MB`)
- **Applies To**: CSV, Excel, PDF document uploads
- **Validation**: Enforced at application layer before processing

#### Configuration
```python
# In config.py
MAX_UPLOAD_SIZE_MB: int = 50

# In ingest.py
MAX_FILE_SIZE_BYTES = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
```

### Security Headers

Automatically applied to all responses:
```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
Strict-Transport-Security: max-age=31536000; includeSubDomains
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

---

## Audit Trail & Logging

### Activity Logging

All sensitive operations are logged in the `activity_logs` table:

#### Logged Events
- User login/logout
- Password changes
- Session revocations
- User creation
- Data ingestion
- Quarantine operations
- Audit chain modifications
- Review queue updates

#### Log Structure
```python
class ActivityLog:
    id: int
    actor: str              # User email
    action: str             # Action identifier
    category: str           # auth, data, audit, review
    detail: str             # JSON detail string
    ip_address: str
    created_at: datetime
```

#### Example
```json
{
  "actor": "admin@tenderguard.gov",
  "action": "password_changed",
  "category": "auth",
  "detail": {
    "revoked_sessions": 2,
    "ip": "192.168.1.100"
  },
  "created_at": "2024-01-15T10:30:00Z"
}
```

### Cryptographic Audit Ledger

Immutable SHA-256 blockchain-style audit trail for critical evidence:

#### Chain Structure
Each block contains:
- Previous block hash (SHA-256)
- Timestamp
- Event data (action, entity, actor)
- Current block hash

#### Verification
```bash
POST /api/v1/audit/verify

Response:
{
  "valid": true,
  "total_blocks": 150,
  "broken_links": [],
  "chain_integrity": "INTACT"
}
```

#### Tamper Detection
Any modification to historical blocks breaks the hash chain:
```json
{
  "valid": false,
  "broken_links": [
    {"block_id": 42, "expected_hash": "abc123...", "actual_hash": "def456..."}
  ],
  "chain_integrity": "COMPROMISED"
}
```

### Structured Logging

All API requests logged in JSON format:
```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "method": "POST",
  "path": "/api/v1/auth/login",
  "status_code": 200,
  "duration_ms": 45.2,
  "client_ip": "192.168.1.100"
}
```

---

## Input Validation

### Request Validation

All endpoints use Pydantic models for automatic validation:

#### Example: Login Request
```python
class LoginRequest(BaseModel):
    email: str              # Email format validation
    password: str           # Non-empty string

# Automatic validation
@router.post("/login")
def login(payload: LoginRequest, ...):
    # payload.email and payload.password already validated
```

#### Password Strength
```python
# Development: 6 character minimum
if len(password) < 6:
    raise HTTPException(422, "Password must be at least 6 characters")

# Production: 12 character minimum
if is_production and len(password) < 12:
    raise HTTPException(422, "Production requires 12+ character passwords")

# Reject common weak passwords
weak_passwords = ["demo123", "password", "admin", "admin123", "changeme"]
if password in weak_passwords:
    raise HTTPException(422, "Weak password not allowed")
```

### SQL Injection Prevention

All database operations use SQLAlchemy ORM with parameterized queries:

```python
# SAFE - Parameterized query
user = db.query(User).filter(User.email == email_input).first()

# NEVER do this - SQL injection vulnerable:
# db.execute(f"SELECT * FROM users WHERE email = '{email_input}'")
```

### File Upload Validation

```python
# Size validation
if file.size > MAX_FILE_SIZE_BYTES:
    raise HTTPException(413, f"File too large (max {MAX_UPLOAD_SIZE_MB}MB)")

# Content type validation
allowed_types = ["text/csv", "application/vnd.ms-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"]
if file.content_type not in allowed_types:
    raise HTTPException(415, "Unsupported file type")

# Sanitize filename
safe_filename = re.sub(r'[^\w\s\-\.]', '', filename)
```

### Cross-Site Scripting (XSS) Prevention

- All API responses are JSON (not HTML)
- Security headers prevent inline script execution
- Frontend uses React with automatic XSS protection
- No `dangerouslySetInnerHTML` usage

---

## Security Testing

### Authorization Tests

Test that protected endpoints properly reject unauthorized access:

```python
# Test: Unauthenticated access denied
response = client.get("/api/v1/vendors")
assert response.status_code == 401

# Test: Admin-only endpoint rejects non-admin
response = client.post(
    "/api/v1/auth/users",
    headers={"Authorization": f"Bearer {auditor_token}"},
    json={...}
)
assert response.status_code == 403

# Test: Valid auth succeeds
response = client.get(
    "/api/v1/vendors",
    headers={"Authorization": f"Bearer {valid_token}"}
)
assert response.status_code == 200
```

### Input Validation Tests

```python
# Test: Malformed JSON rejected
response = client.post(
    "/api/v1/auth/login",
    data="invalid{json"
)
assert response.status_code == 422

# Test: Missing required fields
response = client.post(
    "/api/v1/auth/login",
    json={"email": "test@example.com"}  # Missing password
)
assert response.status_code == 422

# Test: Invalid data types
response = client.post(
    "/api/v1/auth/login",
    json={"email": 12345, "password": "test"}  # Email should be string
)
assert response.status_code == 422
```

### Rate Limiting Tests

```python
# Test: Rate limit enforcement
for i in range(16):  # Exceed 15 req/min limit
    response = client.post("/api/v1/auth/login", json={...})

assert response.status_code == 429
assert "Retry-After" in response.headers
```

### Session Revocation Tests

```python
# Test: Password change revokes other sessions
# 1. Create two sessions for same user
token1 = login_user("user@example.com")
token2 = login_user("user@example.com")

# 2. Change password with token1
response = client.post(
    "/api/v1/auth/change-password",
    headers={"Authorization": f"Bearer {token1}"},
    json={"current_password": "old", "new_password": "new"}
)
assert response.json()["revoked_sessions"] == 1

# 3. Verify token2 is revoked
response = client.get(
    "/api/v1/auth/me",
    headers={"Authorization": f"Bearer {token2}"}
)
assert response.status_code == 401

# 4. Verify token1 still works
response = client.get(
    "/api/v1/auth/me",
    headers={"Authorization": f"Bearer {token1}"}
)
assert response.status_code == 200
```

---

## Incident Response

### Security Incident Checklist

#### 1. Detection & Analysis
- [ ] Identify affected systems/accounts
- [ ] Determine attack vector
- [ ] Assess scope of compromise
- [ ] Collect logs and evidence
- [ ] Document timeline

#### 2. Containment
- [ ] Revoke compromised sessions
- [ ] Disable affected user accounts
- [ ] Block malicious IP addresses
- [ ] Isolate affected systems if necessary
- [ ] Rotate compromised credentials

#### 3. Eradication
- [ ] Remove malicious code/backdoors
- [ ] Patch vulnerabilities
- [ ] Update security rules
- [ ] Verify system integrity

#### 4. Recovery
- [ ] Restore from clean backups if needed
- [ ] Re-enable services gradually
- [ ] Monitor for additional attacks
- [ ] Verify audit logs

#### 5. Post-Incident
- [ ] Document lessons learned
- [ ] Update security procedures
- [ ] Conduct security training
- [ ] Implement additional controls

### Common Scenarios

#### Compromised User Account
```bash
# 1. Revoke all sessions
POST /api/v1/auth/logout-all
Authorization: Bearer <admin-token>
X-Target-User: compromised@example.com

# 2. Force password reset
# Disable account temporarily
# Review activity logs for suspicious actions
SELECT * FROM activity_logs 
WHERE actor = 'compromised@example.com' 
AND created_at > NOW() - INTERVAL '24 hours';

# 3. Check for data exfiltration
# Review audit logs for bulk exports
```

#### Brute Force Attack Detected
```bash
# 1. Check rate limit violations
# Automatically blocked by rate limiter (429 responses)

# 2. Review failed login attempts
SELECT ip_address, COUNT(*) 
FROM activity_logs 
WHERE action = 'user_login' 
AND detail LIKE '%Failed login%'
GROUP BY ip_address 
HAVING COUNT(*) > 10;

# 3. Consider IP blocklist at firewall level
```

#### Suspicious Data Access Pattern
```bash
# 1. Review activity logs
SELECT * FROM activity_logs 
WHERE actor = 'suspect@example.com'
ORDER BY created_at DESC;

# 2. Check audit ledger integrity
POST /api/v1/audit/verify

# 3. Review data exports
SELECT * FROM activity_logs 
WHERE action IN ('DATA_EXPORT', 'QUARANTINE_EXPORT')
AND actor = 'suspect@example.com';
```

### Contact Information

**Security Team**: security@your-organization.gov  
**Incident Response**: incident@your-organization.gov  
**24/7 Hotline**: +1-XXX-XXX-XXXX

---

## Maintenance & Updates

### Regular Security Tasks

#### Daily
- Monitor failed login attempts
- Review rate limit violations
- Check error logs for anomalies

#### Weekly
- Review activity logs
- Verify audit chain integrity
- Check for security updates

#### Monthly
- Access review (remove inactive accounts)
- Rotate database credentials
- Update dependencies
- Security training review

#### Quarterly
- Penetration testing
- Security audit
- Disaster recovery test
- Update security documentation

### Dependency Updates

```bash
# Check for security vulnerabilities
cd backend
pip list --outdated
pip-audit

cd ../frontend
npm audit
npm outdated

# Update with testing
# Never update all at once in production
# Test each update in staging first
```

---

## References

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)
- [CIS Controls](https://www.cisecurity.org/controls)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [GDPR Compliance](https://gdpr.eu/)

---

**Last Updated**: 2024-01-15  
**Version**: 1.0  
**Maintained By**: TenderGuard AI Security Team
