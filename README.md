# TenderGuard AI

**AI-Powered Procurement Fraud Detection & Risk Intelligence Platform**

TenderGuard AI is a fraud detection and risk intelligence platform for government procurement built with **FastAPI**, **PostgreSQL**, **XGBoost / scikit-learn / spaCy**, and **React + TypeScript**. It ingests tender documents (CSV, Excel, and PDF with OCR fallback), detects bid-rigging and collusion patterns, explains risk scores down to individual detector contributions, and records audit actions on a tamper-evident SHA-256 hash chain.

**Focus**: This system concentrates on **AI fraud investigation** capabilities rather than attempting to be a complete e-procurement platform.

---

## Key Features

### Multi-Signal Risk & Bid-Rigging Detection
- **Price Anomaly Detection**: Uses `IsolationForest` (`scikit-learn`) per tender category with a z-score fallback for small sample sizes.
- **Repeated Winner Detection**: Tracks historical win concentration per department over a configurable sliding window.
- **Vendor Relationship Detection**: Identifies shared directors, addresses, bank accounts, and co-bidding history across competing bidders.
- **Collusion Pattern Detectors**: Dedicated detectors for **Bid Rotation**, **Cover Bidding**, and **Complementary Bidding**.
- **Calibrated Leakage-Free XGBoost Model**: `v3.1-calibrated-leakage-free` trained on 31,021 time-aware records (`0.8253` ROC-AUC, `1.0000` precision, `0.0499` calibrated Brier score) with exact TreeSHAP local explanations.

### Explainability, Simulation & Network Intelligence
- **Factor Breakdown & Plain-English Explanations**: Per-tender feature contributions and counterfactual risk analysis (`GET /api/v1/tenders/{id}/risk`).
- **Collusion Network & Temporal Cartel Drift**: Graph analytics for uncovering vendor clusters and emerging bid-rigging cohorts (`/collusion`).
- **Cross-Department Risk Contagion** *(Research Prototype)*: Experimental propagation modeling across government departments (`/contagion`) — not production validated.
- **Bid-Rigging Simulator & Calibration Lab**: Synthetic scenario simulation and threshold calibration (`/simulator`, `/model-studio`).
- **Cryptographic Audit Ledger**: Backward-linked SHA-256 hash chain for tamper-evident audit logging (`/integrity`).
- **Human-in-the-Loop Review Queue**: Priority triage and case management for auditor investigation (`/review-queue`).

### Document Ingestion & Quarantine Pipeline
- **Structured & Unstructured Ingestion**: Supports CSV, `.xlsx` (`openpyxl`), text PDFs (`pdfplumber` / `PyMuPDF`), and scanned PDFs (`pytesseract`).
- **spaCy NLP Entity Extraction**: Extracts vendor organizations, monetary amounts, dates, and department references (`en_core_web_sm`).
- **Validation & Quarantine**: Invalid or malformed uploads are isolated in a quarantine queue for inspection and resolution.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend API** | FastAPI, Uvicorn, Gunicorn, Pydantic v2, SQLAlchemy 2.0, Alembic |
| **Database** | PostgreSQL 16 |
| **ML & NLP** | XGBoost, scikit-learn, SHAP, spaCy (`en_core_web_sm`), pandas |
| **Document Processing** | pdfplumber, PyMuPDF (`fitz`), pytesseract, Pillow, openpyxl |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Radix UI, Recharts, Framer Motion |
| **Infrastructure** | Docker, Docker Compose, Nginx reverse proxy |
| **Testing** | pytest, pytest-asyncio, httpx |

---

## Project Structure

```text
.
├── backend/
│   ├── alembic/                 # Database migrations (0001–0006)
│   ├── app/
│   │   ├── api/endpoints/       # FastAPI routers (auth, tenders, ingest, scoring, collusion, etc.)
│   │   ├── core/                # Config, database session, JWT & PBKDF2 security
│   │   ├── models/              # SQLAlchemy ORM models
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   └── services/            # ML detectors, XGBoost scoring, NLP, PDF extraction, audit ledger
│   ├── ml/                      # Trained XGBoost model, metadata, and labeled dataset
│   ├── scripts/                 # Seeding, dataset import, scoring, and model training scripts
│   ├── tests/                   # Pytest suite (scoring, NLP, validators, extended suite)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── public/                  # Sample bid CSV for quick testing
│   ├── src/
│   │   ├── components/          # Charts, risk gauges, modals, command palette, sidebar
│   │   ├── contexts/            # Auth & theme providers
│   │   ├── pages/               # Dashboard, Tenders, Vendors, Collusion, Simulator, Portals, etc.
│   │   └── services/            # Axios API client
│   ├── Dockerfile
│   └── package.json
├── docs/
│   ├── system_architecture.mermaid
│   └── TenderGuard_AI.postman_collection.json
├── nginx/
│   └── nginx.conf               # Reverse proxy config for production stack
├── docker-compose.yml           # Development stack (db, backend, frontend)
├── docker-compose.prod.yml      # Production stack (nginx, db, backend, frontend)
└── government-procurement-via-gebiz.csv
```

---

## Quick Start

### Option 1: Docker Compose (Recommended)

1. **Clone the repository**
   ```bash
   git clone https://github.com/ankita12365/TenderGuard-AI.git
   cd TenderGuard-AI
   ```

2. **Start the development stack** (PostgreSQL + FastAPI + React/Vite)
   ```bash
   docker compose up --build
   ```

3. **Run database migrations & access the application**
   ```bash
   docker compose exec backend alembic upgrade head
   ```
   - **Frontend UI**: http://localhost:3000 (Demo login: `user@tenderguard.gov` / `demo123`)
   - **Backend API**: http://localhost:8000
   - **Swagger / OpenAPI Docs**: http://localhost:8000/docs
   - **ReDoc**: http://localhost:8000/redoc
   - **Demo Datasets**: Upload or download scenarios from `sample_data/demo/` in the **Data Import Centre** (see [`sample_data/README.md`](sample_data/README.md))

For the production stack behind Nginx (port `80`):
```bash
docker compose -f docker-compose.prod.yml up --build -d
```

### Option 2: Local Development (Without Docker)

#### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Update DATABASE_URL in .env to point to your PostgreSQL instance
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

#### Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Running Tests

### Backend (`pytest`)
```bash
cd backend
pytest -v
```
All **145** backend unit and integration tests pass cleanly.

### Frontend (`vitest`, TypeScript & Vite build)
```bash
cd frontend
npm test
npx tsc --noEmit
npm run build
```

---

## Documentation

- [Technical Documentation](docs/PROJECT_TECHNICAL_DOCUMENTATION.md) — Architecture, ER & Data Flow diagrams, ML methodology, experimental results, security, and demonstration guide.
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md) & [Project Status](docs/PROJECT_STATUS.md).
- [Sample Templates & Demo Datasets](sample_data/README.md).

---

## Environment Configuration

See [`backend/.env.example`](backend/.env.example) for available environment variables:

| Variable | Description | Default |
| --- | --- | --- |
| `APP_NAME` | Application title | `TenderGuard AI` |
| `DEBUG` | Enable debug mode | `false` |
| `DATABASE_URL` | PostgreSQL connection URI | `postgresql://tenderguard:tenderguard@db:5432/tenderguard` |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins | `http://localhost:3000,http://frontend:3000` |
| `SCORE_WEIGHT_PRICE_ANOMALY` | Weight for price anomaly detector | `0.40` |
| `SCORE_WEIGHT_REPEATED_WINNER` | Weight for repeated winner detector | `0.30` |
| `SCORE_WEIGHT_VENDOR_RELATION` | Weight for vendor relation detector | `0.30` |
| `JWT_SECRET_KEY` | Secret key for HMAC-SHA256 JWT signing | *(override in production)* |
| `ENVIRONMENT` | `development` \| `production` | `development` |
| `DEMO_MODE` | Enable demo tamper/repair operations (`false` in production) | `false` |

### Secure Production Deployment Checklist

1. **Set strong secrets**: Generate a 64-character hex `JWT_SECRET_KEY` and set `ENVIRONMENT=production` and `DEMO_MODE=false`.
2. **Never use default demo passwords**: Set an explicit `DEFAULT_USER_PASSWORD` (12+ characters; `demo123` / `admin123` / `changeme` are rejected in production).
3. **Run database migrations**: Execute `alembic upgrade head` before starting `uvicorn` / `gunicorn`.
4. **Serve over HTTPS/TLS**: Deploy with `docker-compose.prod.yml` behind Nginx (`nginx/nginx.conf`) so `HttpOnly; Secure; SameSite=Lax` session cookies (`tg_session`) are protected in transit.

---

## API Overview

All endpoints are mounted under `/api/v1` (see [`docs/TenderGuard_AI.postman_collection.json`](docs/TenderGuard_AI.postman_collection.json)):

- `/api/v1/auth` — Authentication & JWT login
- `/api/v1/health` — Service & database health checks
- `/api/v1/tenders` — Tender CRUD, filtering, and risk details
- `/api/v1/ingest` — CSV, Excel, and PDF ingestion with templates
- `/api/v1/quarantine` — Quarantined record inspection & resolution
- `/api/v1/score` — Composite & batch risk scoring
- `/api/v1/analytics` — Dashboard & department risk analytics
- `/api/v1/vendors` — Vendor profiles & relationship graphs
- `/api/v1/review` — Human-in-the-loop review queue & case notes
- `/api/v1/collusion` — Collusion network & temporal cartel drift
- `/api/v1/propagation` — Cross-department risk contagion (research)
- `/api/v1/simulator` — Bid-rigging simulator & calibration
- `/api/v1/audit` — Cryptographic SHA-256 audit ledger
- `/api/v1/reports` — Forensic PDF audit dossier generation

**Note**: Portal features (government procurement portal, vendor portal, public transparency portal) have been removed to focus on core fraud detection capabilities. E-signature and EMD payment system features are not implemented.
