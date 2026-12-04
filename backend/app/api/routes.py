"""
TenderGuard AI — Complete Production API Routes.
Mounts:
  /auth, /health, /tenders, /ingest, /quarantine, /score, /analytics, /vendors, /review,
  /collusion, /simulator, /propagation, /reports, /audit, /portal
"""
from fastapi import APIRouter

from app.api.endpoints import health, tenders
from app.api.endpoints.auth        import router as auth_router
from app.api.endpoints.ingest      import router as ingest_router
from app.api.endpoints.pdf_ingest  import router as pdf_ingest_router
from app.api.endpoints.quarantine  import router as quarantine_router
from app.api.endpoints.scoring     import router as scoring_router
from app.api.endpoints.scoring     import risk_router
from app.api.endpoints.analytics   import router as analytics_router
from app.api.endpoints.vendors     import router as vendors_router
from app.api.endpoints.review      import router as review_router
from app.api.endpoints.collusion   import router as collusion_router
from app.api.endpoints.simulator   import router as simulator_router
from app.api.endpoints.propagation import router as propagation_router
from app.api.endpoints.reports     import router as reports_router
from app.api.endpoints.audit       import router as audit_router
from app.api.endpoints.mvp_portal  import router as portal_router

api_router = APIRouter()

# ── Core ──────────────────────────────────────────────────────────────────────
api_router.include_router(auth_router,      prefix="/auth",      tags=["auth"])
api_router.include_router(health.router,    prefix="/health",    tags=["health"])
api_router.include_router(tenders.router,   prefix="/tenders",   tags=["tenders"])

# ── Ingestion ─────────────────────────────────────────────────────────────────
api_router.include_router(ingest_router,     prefix="/ingest",    tags=["ingestion"])
api_router.include_router(pdf_ingest_router, prefix="/ingest",    tags=["ingestion"])

# ── Quarantine ────────────────────────────────────────────────────────────────
api_router.include_router(quarantine_router, prefix="/quarantine", tags=["quarantine"])

# ── Risk scoring & Counterfactual ─────────────────────────────────────────────
api_router.include_router(scoring_router, prefix="/score",   tags=["scoring"])
api_router.include_router(risk_router,    prefix="/tenders", tags=["scoring"])

# ── Analytics & Leaders ───────────────────────────────────────────────────────
api_router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])

# ── Vendors ───────────────────────────────────────────────────────────────────
api_router.include_router(vendors_router, prefix="/vendors", tags=["vendors"])

# ── Review / notes / activity ─────────────────────────────────────────────────
api_router.include_router(review_router, tags=["review"])

# ── Novelty 1: Collusion Network & Temporal Cartel Drift ──────────────────────
api_router.include_router(collusion_router, prefix="/collusion", tags=["collusion"])

# ── Novelty 3: Cross-Department Risk Contagion Propagation ────────────────────
api_router.include_router(propagation_router, prefix="/propagation", tags=["propagation"])

# ── Novelty 4: Bid-Rigging Simulator & Calibration Lab ────────────────────────
api_router.include_router(simulator_router, prefix="/simulator", tags=["simulator"])

# ── Novelty 5: Cryptographic Blockchain Ledger & Tamper Proof Chain ───────────
api_router.include_router(audit_router, prefix="/audit", tags=["audit"])

# ── Forensic PDF Audit Dossiers ───────────────────────────────────────────────
api_router.include_router(reports_router, prefix="/reports", tags=["reports"])

# ── Multi-Role E-Procurement Governance Suite ─────────────────────────────────
api_router.include_router(portal_router, prefix="/portal", tags=["portal"])
