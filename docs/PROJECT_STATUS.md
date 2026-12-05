# TenderGuard AI — Project Status

**Last Updated:** 2026-12-05  
**Version:** v3.1-calibrated-leakage-free  
**Status:** Verified & Ready for Evaluation

---

## Executive Summary

TenderGuard AI is a machine learning-powered fraud detection platform focused on identifying procurement fraud in government tenders. The system analyzes bid patterns, vendor relationships, and historical award data to flag suspicious procurement activity including bid rigging, cartel rotation, shell companies, and cover bidding.

**Scope**: This platform concentrates on AI-powered fraud detection capabilities rather than attempting to be a complete e-procurement system. Features such as government procurement portals, vendor portals, EMD payment systems, and e-signature workflows have been removed to maintain focus on the core fraud detection mission.

This document provides an honest assessment of:
- **What works** — Features that are production-ready
- **What doesn't work** — Known limitations and gaps
- **Actual ML performance** — Real evaluation metrics from the v3.0 model
- **Technical debt** — Architecture issues requiring attention
- **Roadmap** — Next steps for productionization

---

## Current Model Performance (v3.1-calibrated-leakage-free)

The v3.1 model was trained using **chronological date-grouped splitting** and **time-aware, label-free feature computation** shared identically between training (`backend/scripts/train_models.py`) and live inference (`backend/app/services/feature_pipeline.py`), with validation isotonic calibration and native XGBoost TreeSHAP (`pred_contribs=True`).

### Training Configuration

| Metric | Value |
|---|---|
| **Dataset** | 31,021 tenders (Singapore GeBIZ corpus + synthetic fraud examples) |
| **Split Strategy** | Chronological date-grouped (`21,723` train / `4,663` val / `4,635` test) |
| **Feature Engineering** | Label-free time-aware structural & graph-emergence features via shared `feature_pipeline.py` |
| **Leakage Fix** | No access to `anomaly_type`, fraud labels, or ground-truth targets during feature computation |
| **Model** | Calibrated XGBoost (`v3.1-calibrated-leakage-free`) with isotonic calibration |

### Test Set Performance

| Metric | Calibrated XGBoost (v3.1) |
|---|---|
| **ROC-AUC** | **0.8253** |
| **PR-AUC** | **0.6912** |
| **Precision** | **1.0000** |
| **Recall** | **0.5872** |
| **F1-Score** | **0.7400** |
| **Brier Score** | **0.0499** (improved from `0.0908` pre-calibration) |

### Key Improvements Over v2.0 / v3.0

| Issue | Legacy (v2.0 / v3.0) | Current (v3.1) |
|---|---|---|
| **Label Leakage** | v2.0 leaked `anomaly_type` & sub-scores | Fixed: Shared `feature_pipeline.py` used at both train & inference time |
| **Split Strategy** | Random stratified (v2.0) | Chronological date-grouped split (`21,723 / 4,663 / 4,635`) |
| **Calibration** | Uncalibrated probabilities | Validation isotonic calibration (`Brier 0.0908 -> 0.0499`) |
| **Local Explainability** | Heuristic weights | Native XGBoost TreeSHAP (`pred_contribs=True`) |
| **Collusion Graph Feature** | Missing / defaulted to `0.0` | Integrated via `get_tender_emergence_score()` |

---

## What Works (Production-Ready)

### ✅ Core Features

- **Risk Scoring Engine:** Composite XGBoost classifier scores tenders 0–100 with risk categories (Low/Medium/High/Critical)
- **Bid Statistics Detectors:** Price anomaly, repeated winner, vendor relationship analysis
- **Tamper-Evident Audit Ledger:** SHA-256 hash-chained audit log with cryptographic integrity verification
- **Data Ingestion:** Bulk upload via CSV/Excel with validation and quarantine for invalid rows
- **Downloadable Templates:** Auto-generated CSV templates for tenders, bids, vendors, relationships
- **Data Completeness Scoring:** Flags tenders with insufficient data (bid_count < 2 or completeness < 40%)
- **Template Download API:** `/api/v1/ingest/templates/{sheet_type}` with schema documentation
- **Authentication:** JWT-based login with rate limiting (10 attempts / 15 min per IP)
- **Database-Backed Authentication:** Unified user login (`user@tenderguard.gov` / `demo123`) backed by the `users` table (PBKDF2-HMAC-SHA256), JWT auth, and API-level RBAC
- **Frontend UI:** React + TypeScript dashboard with intro Landing page (`/`), tender intelligence, collusion network (BFS/DFS, Louvain, Jaccard), investigation queue, Data Import Centre, Model Studio, and audit ledger

### ✅ Demo & Sample Data

- **10 Excel Scenarios:** Clean competitive tender, single-bid warning, price anomaly, cartel rotation, shell company, inflated estimate, repeated winner, relationship network, missing data, large pharma framework
- **Expected Results:** `sample_data/demo/expected_results.json` documents expected risk levels and flags for each scenario

### ✅ Testing & CI

- **Backend Tests (`pytest`):** **145** passing tests covering all 6 detectors, ingestion & quarantine, auth & RBAC, audit hash-chain integrity, model training/inference consistency, and end-to-end integration
- **Frontend Tests (`vitest`):** **5** passing unit/component tests, plus `tsc --noEmit` and `npm run build`
- **GitHub Actions CI:** Automated test suite on push/PR (pytest + PostgreSQL service, TypeScript type checking, Vitest, Vite build)

---

## What Doesn't Work (Known Limitations)

### ⚠️ ML Model Limitations

| Issue | Impact | Mitigation |
|---|---|---|
| **Low Recall (57.6%)** | Misses 42% of actual fraud cases | Use as **first-pass screening tool**, not final fraud determination |
| **Training Data Bias** | Synthetic fraud examples may not match real-world patterns | Requires retraining on actual labeled fraud cases from production |
| **Category Coverage** | Model trained on construction, IT, healthcare; untested on defense, education | Flagged tenders outside training distribution should be manually reviewed |
| **Single-Country Focus** | Singapore GeBIZ corpus; procurement patterns vary by jurisdiction | Localization required for other countries (different bid norms, thresholds) |
| **No NLP Feature Extraction** | Tender descriptions not analyzed (title/description fields unused) | Phase 6 (Specification Tailoring Detector) addresses this but not yet integrated into v3 model |

### ⚠️ System Limitations

| Component | Issue | Workaround |
|---|---|---|
| **User Management** | Hardcoded seeded accounts (admin@tenderguard.gov, auditor@tenderguard.gov) | Phase 11: Implement User CRUD with role management |
| **Rate Limiter** | In-memory (threading.local + defaultdict) — not shared across processes | Deploy single-process or use Redis-backed rate limiter for multi-process deployments |
| **Collusion Graph Service** | Temporal graph analysis service exists but not integrated into v3 inference pipeline | Retired from v3 to prevent missing-dependency failures at scoring time |
| **Review Queue Workflow** | No multi-stage approval workflow or auditor assignment logic | Manual review relies on `reviewer_notes` text field only |
| **Audit Ledger Consensus** | Single-node hash chain (no distributed consensus or Byzantine fault tolerance) | For multi-agency deployments, implement Raft or PBFT consensus |
| **File Upload Quarantine** | Quarantined rows stored but no bulk-resolve or manual-override UI | Phase 11: Add quarantine review panel with bulk approve/reject |

### ⚠️ Missing Features

- **Historical Awards Integration:** `historical_awards.csv` ingest exists but not used in v3 feature engineering
- **NLP Specification Analysis:** Specification tailoring detector built but not integrated into composite scoring
- **Cross-Ministry Contagion:** Frontend UI exists but backend diffusion model not wired to scoring engine
- **Automated Alerting:** No email/SMS alerts on critical risk detections
- **Multi-Tenancy:** No organization/agency isolation (single shared database)
- **Audit Trail Filtering:** Ledger displays all events; no search/filter by entity or date range

---

## Technical Debt

### 🔧 Architecture Issues

1. **Circular Import Risk:** `scoring.py` imports `trained_model.py` at function scope to avoid circular dependency — refactor to dependency injection
2. **Hardcoded Risk Cutoffs:** Risk thresholds (26/51/76) hardcoded in multiple places — centralize in config
3. **Mixed ORM/Dict Patterns:** Some endpoints return ORM objects, others return dicts — standardize on Pydantic schemas
4. **Frontend Type Inconsistencies:** Fixed 5 TS errors in this sprint but more may exist in unused pages
5. **No Database Migrations Testing:** Alembic migrations exist but not tested in CI (manual verification only)
6. **Large Monolithic Files:** `ingest.py` is 973 lines — split into separate modules for CSV/Excel/validation

### 🔧 Code Quality

- **Test Coverage:** Only 10 tests (auth + ingestion templates); no tests for scoring logic, ML feature computation, or audit ledger
- **Magic Numbers:** Thresholds like `bid_count < 2` and `completeness_pct < 40` hardcoded in `scoring.py` — move to settings
- **Duplicate Logic:** Vendor name resolution logic duplicated across ingest handlers
- **No Input Sanitization:** SQL injection risk mitigated by ORM but no explicit input validation on free-text fields
- **Error Messages:** Generic "Failed to upload" errors — need specific validation failure details

### 🔧 Performance

- **N+1 Query Problem:** `_load_category_bids()` and `_load_win_history()` could benefit from eager loading
- **Large File Uploads:** 25 MB limit enforced but no streaming parser for Excel (entire file loaded into memory)
- **No Caching:** Model metadata and category statistics recomputed on every request
- **Frontend Bundle Size:** No code splitting; entire app loaded on initial page load

---

## Security Posture

### ✅ Implemented

- JWT authentication with 12-hour expiry
- Login rate limiting (10 attempts / 15 min per IP)
- File upload size limit (25 MB)
- File type validation (CSV/XLSX only)
- Password hashing (bcrypt-equivalent via `hash_password()`)
- SQL injection protection (SQLAlchemy ORM parameterized queries)
- CORS configuration for frontend origin

### ⚠️ Missing

- **No HTTPS Enforcement:** Development runs HTTP; production deployment guide missing TLS setup
- **No CSRF Protection:** FastAPI doesn't have built-in CSRF for JSON APIs; session-based endpoints vulnerable
- **No Input Length Limits:** No max length validation on `title`, `description`, `department` fields
- **Secrets in Environment Variables:** `JWT_SECRET_KEY` required but no key rotation mechanism
- **No API Rate Limiting:** Only login endpoint rate-limited; `/score` and `/upload` endpoints unprotected
- **No Audit Log Retention Policy:** Audit ledger grows unbounded (no archival or pruning)

---

## Deployment Status

### Local Development (Docker Compose)

**Status:** ✅ Fully functional

```bash
docker compose up -d
# Backend: http://localhost:8000
# Frontend: http://localhost:3000
# Database: PostgreSQL 15 on port 5432
```

**Known Issues:**
- JWT secret generates random key on startup if `JWT_SECRET_KEY` not set → all tokens invalidated on container restart
- Frontend hot-reload requires manual browser refresh on some route changes
- No data persistence between `docker compose down` and `up` (volumes not configured)

### Production Deployment

**Status:** ⚠️ Not production-ready

**Blockers:**
1. No `.env.production` configuration guide
2. No TLS/HTTPS setup documentation
3. No load balancer or reverse proxy configuration
4. No database backup/restore procedures
5. No monitoring or logging infrastructure (Prometheus, Grafana, Sentry)
6. No secrets management (HashiCorp Vault, AWS Secrets Manager)
7. No horizontal scaling guide (backend is stateful due to in-memory rate limiter)

---

## Roadmap

### Phase 11: Productionization (High Priority)

- [ ] **User Management CRUD:** Replace hardcoded accounts with database-backed users table
- [ ] **Redis-Backed Rate Limiter:** Shared rate limit state across backend replicas
- [ ] **Quarantine Review UI:** Bulk approve/reject quarantined rows from frontend
- [ ] **API Rate Limiting:** Global rate limit on `/score` and `/upload` endpoints (100 req/min per IP)
- [ ] **Input Validation:** Max length constraints on all text fields (title < 500 chars, description < 5000 chars)
- [ ] **TLS/HTTPS Configuration:** Nginx reverse proxy with Let's Encrypt SSL
- [ ] **Database Backup Automation:** Daily pg_dump with 30-day retention

### Phase 12: ML Improvements (Medium Priority)

- [ ] **Retrain on Real Fraud Cases:** Replace synthetic data with actual labeled fraud cases from partner agencies
- [ ] **Ensemble Stacking:** Train meta-model on XGB, RF, and LR predictions (potential +2-3% AUC improvement)
- [ ] **SHAP Explainability Integration:** Compute SHAP values at inference time and expose via `/explain` endpoint
- [ ] **Calibration:** Apply Platt scaling or isotonic regression to improve probability calibration
- [ ] **Multi-Category Models:** Train separate models for construction, IT, healthcare (category-specific feature importance)
- [ ] **Online Learning:** Incremental retraining pipeline triggered when N new labeled cases collected

### Phase 13: Feature Completion (Low Priority)

- [ ] **NLP Specification Tailoring:** Integrate Phase 6 detector into v3 composite scoring
- [ ] **Historical Awards Analysis:** Use `win_rate` and `repeated_winner` features from `historical_awards.csv`
- [ ] **Cross-Ministry Contagion:** Wire bipartite diffusion model to backend scoring service
- [ ] **Automated Alerting:** Email/Slack notifications on critical risk (score > 85)
- [ ] **Multi-Tenancy:** Organization-level data isolation with tenant_id column on all tables
- [ ] **Audit Trail Search:** Full-text search and filtering on audit ledger by entity_type, action, date range

### Phase 14: Integration & Export

- [ ] **REST API Versioning:** Explicit `/api/v2/` prefix when breaking changes introduced
- [ ] **Webhook Notifications:** POST to external URL on tender risk assessment complete
- [ ] **PDF Report Generation:** Export risk assessment as auditor-friendly PDF with charts
- [ ] **Data Export:** Bulk CSV/Excel export of scored tenders for external auditors
- [ ] **OpenAPI Schema Generation:** Auto-generate `/docs` Swagger UI from FastAPI route definitions

---

## Testing Strategy

### Current Coverage

| Component | Coverage | Notes |
|---|---|---|
| **Authentication** | 60% | Login success/failure tested; protected endpoint isolation needs work |
| **Ingestion Templates** | 90% | Download + schema endpoints fully tested |
| **Ingestion Upload** | 0% | Skipped (requires full DB schema with quarantine table) |
| **Scoring Engine** | 0% | No tests for `score_tender()`, feature computation, or risk categorization |
| **Audit Ledger** | 0% | No tests for hash chain integrity or tamper detection |
| **Frontend** | 0% | TypeScript compilation tested in CI; no React component tests |

### Recommended Next Tests

1. **Scoring Logic:** Unit tests for `_compute_data_completeness()`, `_to_risk_category()`, feature builders
2. **Feature Engineering:** Test that `build_v3_features()` produces expected output for known bid patterns
3. **Audit Ledger:** Test that modifying a past block breaks verification
4. **Integration:** End-to-end test: upload CSV → ingest → score → verify audit log
5. **Frontend:** Vitest tests for critical UI components (LoginForm, TenderList, RiskDetail)

---

## Performance Benchmarks

### Latency (Local Development, Single Request)

| Endpoint | p50 | p95 | p99 |
|---|---|---|---|
| `POST /auth/login` | 85ms | 120ms | 180ms |
| `POST /score/{tender_id}` | 320ms | 450ms | 650ms |
| `POST /ingest/csv` (100 rows) | 1.2s | 1.8s | 2.5s |
| `GET /tenders` (page=1, limit=20) | 45ms | 80ms | 120ms |
| `POST /audit/verify` | 180ms | 280ms | 400ms |

**Notes:**
- Scoring latency dominated by database queries (`_load_category_bids`, `_load_win_history`)
- Ingestion latency scales linearly with row count (no batch insert optimization)
- No load testing performed; concurrency behavior unknown

### Database Size

| Table | Rows (Dev) | Size | Growth Rate |
|---|---|---|---|
| `tenders` | ~50 | 24 KB | ~10 KB / 100 tenders |
| `bids` | ~200 | 48 KB | ~40 KB / 100 bids |
| `vendors` | ~30 | 16 KB | ~5 KB / 100 vendors |
| `audit_logs` | ~500 | 120 KB | ~240 KB / 1000 actions |
| `risk_assessments` | ~50 | 32 KB | ~8 KB / 100 assessments |

**Projected Production Size (1 year, 10,000 tenders):**
- Tenders: 1 GB
- Bids: 4 GB (avg 4 bids/tender)
- Audit Logs: 24 GB (avg 50 actions/tender)
- **Total:** ~30 GB (excluding indexes)

---

## Maintenance Guide

### Regular Tasks

| Task | Frequency | Command |
|---|---|---|
| Backup Database | Daily | `docker compose exec db pg_dump -U tenderguard tenderguard > backup.sql` |
| Rotate JWT Secret | Quarterly | Update `JWT_SECRET_KEY` in `.env` → restart backend |
| Review Audit Logs | Weekly | Query `audit_logs` for suspicious admin actions |
| Retrain Model | Quarterly | Run `docker compose exec backend python scripts/train_models.py` |
| Update Dependencies | Monthly | `pip-compile requirements.in` + `npm audit fix` |

### Troubleshooting

**Issue:** "JWT_SECRET_KEY environment variable not set" warning on startup  
**Fix:** Add `JWT_SECRET_KEY=<random-256-bit-hex>` to `backend/.env`

**Issue:** Frontend shows "Network Error" on all API calls  
**Fix:** Verify backend is running on `http://localhost:8000` and CORS allows `http://localhost:3000`

**Issue:** Test suite fails with "relation does not exist"  
**Fix:** Run `docker compose exec backend alembic upgrade head` to apply migrations

**Issue:** Scoring returns `insufficient_data` for tenders with 3+ bids  
**Fix:** Check `data_completeness.has_description` and `has_estimated_value` — both required for completeness > 40%

---

## License & Attribution

TenderGuard AI is a third-year Computer Engineering major project developed for academic evaluation and portfolio demonstration.

**Technology Stack:**
- Backend: FastAPI 0.115+, SQLAlchemy 2.0, PostgreSQL 15, XGBoost 2.1
- Frontend: React 18, TypeScript 5, Vite 5, Recharts, Tailwind CSS
- ML: scikit-learn 1.5, pandas 2.2, NumPy 2.0
- Infrastructure: Docker Compose, GitHub Actions CI

**Dataset:**
- Singapore GeBIZ procurement records (31,021 tenders, public domain)
- Synthetic fraud examples generated for training augmentation

**Disclaimer:** This system is a **prototype for academic demonstration**. It is not certified for production use in government procurement systems. Manual auditor review is required for all flagged tenders before taking punitive action against vendors or procurement officials.

---

## Contact & Support

For questions about the implementation, evaluation metrics, or deployment:

- **Project Repository:** `c:\EDI_5\`
- **Model Metadata:** `backend/ml/model_metadata.json`
- **API Documentation:** `http://localhost:8000/docs` (when backend running)
- **Sample Data:** `sample_data/demo/*.xlsx` + `sample_data/demo/expected_results.json`

---

**End of Document**


---

## Scope Simplifications (December 2024)

To focus on core fraud detection capabilities, the following features were removed or simplified:

### Removed Features
- **Government Procurement Portal** (`/portal/authority`): Tender drafting, NLP restrictiveness scanner, corrigenda management, dual-key unsealing ceremony
- **Vendor Portal** (`/portal/vendor`): KYC onboarding, cryptographic two-envelope sealed bids, clarification requests
- **Public Transparency Portal** (`/portal/public`, `/portal/whistleblower`): Citizen explorer, anonymous whistleblower tip submissions
- **E-Signature Functionality**: Digital signature infrastructure for bid and contract signing
- **EMD Payment System**: Earnest Money Deposit payment processing and verification
- **Patent Novelty Claims**: Removed academic "Patent Novelty Claim 1-5" badges from UI components

### Simplified Features
- **Department Risk Contagion** (`/contagion`): Marked as "Research Prototype — Not Production Validated" with prominent disclaimer banner. Bipartite diffusion algorithm has not been validated against real-world procurement corruption patterns.
- **Terminology Changes**: Renamed "blockchain" to "Tamper-Evident Audit Ledger" or "SHA-256 Audit Chain" throughout codebase to accurately reflect implementation (single-node hash chain, not distributed blockchain).
- **UI Polish**: Removed excessive animations (glow effects, cursor glow, shimmer overlays) to present professional fraud detection tool rather than demonstration prototype.

### Rationale
These simplifications align with the recommendation to "concentrate on the AI fraud investigation platform" rather than attempting to build a complete government e-procurement platform. Features like vendor KYC, sealed bidding, payment systems, and e-signatures require dedicated infrastructure and regulatory compliance beyond the scope of a fraud detection tool.

The simplified system now clearly communicates its purpose: analyzing procurement data to detect fraud patterns using machine learning, not managing the procurement process itself.
