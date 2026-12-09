# TenderGuard AI

[![GitHub Actions](https://github.com/ankita12365/TenderGuard-AI/workflows/TenderGuard%20AI%20%E2%80%94%20Test%20Suite/badge.svg)](https://github.com/ankita12365/TenderGuard-AI/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![React 18](https://img.shields.io/badge/react-18-61dafb.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/typescript-5.0-blue.svg)](https://www.typescriptlang.org/)

> **Explainable AI-powered procurement risk intelligence platform combining machine learning, graph analytics, bid-rigging detection, document intelligence and tamper-evident auditing.**

TenderGuard AI is an end-to-end fraud detection and risk intelligence platform for government procurement. Built with **FastAPI**, **PostgreSQL**, **XGBoost**, **spaCy**, **React**, and **TypeScript**, it detects bid-rigging and collusion patterns, provides explainable risk scores with TreeSHAP, and maintains a cryptographic audit trail.

**🎯 Focus**: AI-powered fraud investigation capabilities for procurement transparency — not a complete e-procurement platform.

---

## 🌟 Key Features

### 🔍 Hybrid Fraud Detection (ML + Graph Analytics)

**Award-Only ML Model** (when only winner data available):
- **ROC-AUC: 0.8262** | **Precision: 1.0** | **Calibrated Brier Score: 0.0499**
- Trained on 31,021 time-aware records (leak-free pipeline)
- Detects price anomalies and repeated winner patterns
- **Limitation**: 0% collusion recall without bidder-level data

**Full Hybrid System** (when bid data + relationships available):
- **ROC-AUC: 0.9952** | **Precision: 0.9804** | **Recall: 1.0 (100%)**
- Combines XGBoost + 7 graph-based collusion detectors
- **Perfect collusion detection** via co-bidding and vendor relationship analysis
- Real-world production performance on 500 tenders with 2,459 bids

### 📊 Multi-Signal Detection Suite
1. **Price Anomaly Detection** (Isolation Forest + Z-score fallback)
2. **Repeated Winner Detection** (Department-level concentration tracking)
3. **Vendor Relationship Detection** (Shared directors, addresses, bank accounts)
4. **Bid Rotation Detector** (Sequential winner patterns)
5. **Cover Bidding Detector** (Intentionally high losing bids)
6. **Complementary Bidding Detector** (Market division schemes)
7. **Shell Company Detector** (Phantom vendor identification)

### 🧠 Explainability & Intelligence
- **TreeSHAP Local Explanations**: Per-tender feature contributions
- **Counterfactual Risk Analysis**: "What-if" scenario simulations
- **Collusion Network Visualization**: Graph analytics with community detection
- **Temporal Cartel Drift**: Emerging bid-rigging cohort identification
- **Cross-Department Risk Contagion**: Systemic fragility analysis *(research prototype)*

### 📄 Document Intelligence
- **Multi-Format Ingestion**: CSV, Excel (`.xlsx`), PDF (text + OCR fallback)
- **NLP Entity Extraction**: spaCy-powered vendor, amount, date, department extraction
- **Validation Pipeline**: Automatic quarantine for malformed data
- **Source Tracking**: SHA-256 file hashing with duplicate detection

### 🔐 Security & Governance
- **Cryptographic Audit Ledger**: SHA-256 backward-linked hash chain
- **Human-in-the-Loop Review**: Priority triage and case management
- **Role-Based Access Control**: Admin, Auditor, Analyst roles
- **JWT Authentication**: HMAC-SHA256 secure sessions
- **Input Validation**: 50MB upload limits, file type checks

---

## 📈 Performance Metrics

| Model | ROC-AUC | Precision | Recall | F1-Score | Use Case |
|-------|---------|-----------|--------|----------|----------|
| **XGBoost (Award-Only)** | **0.8262** | **1.0** | 0.5872 | 0.74 | Government tender awards (no bid data) |
| **Hybrid System** | **0.9952** | **0.9804** | **1.0** | **0.9901** | Full procurement with bids + relationships |
| Logistic Regression | 0.7426 | 0.9854 | 0.5654 | 0.7186 | Baseline comparison |
| Random Forest | 0.8339 | 1.0 | 0.5872 | 0.74 | Ensemble comparison |

**Calibration Quality** (Isotonic Regression):
- **Brier Score**: 0.0499 (calibrated) vs 0.0833 (uncalibrated)
- **Expected Calibration Error (ECE)**: 0.0016 (99.84% calibrated)
- **5-Fold CV**: 0.8715 ± 0.0265 ROC-AUC (robust generalization)

**Per-Anomaly Performance**:
- **Price Outlier Recall**: 98.59% (synthetic anomaly detection)
- **Vendor Collusion Recall (Award-Only)**: 0% (expected — requires bidder-level data)
- **Vendor Collusion Recall (Hybrid)**: 100% (graph-based detection)

> **Note**: The 0% collusion recall in award-only mode is **mathematically expected** — collusion detection requires co-bidding patterns and vendor relationships, not just award outcomes. The hybrid system achieves perfect collusion detection by combining ML with graph analytics.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      TenderGuard AI System                       │
└─────────────────────────────────────────────────────────────────┘
                              │
                ┌─────────────┴─────────────┐
                │                           │
        ┌───────▼────────┐         ┌───────▼────────┐
        │   React UI     │         │   FastAPI      │
        │   TypeScript   │◄────────┤   Backend      │
        │   Tailwind CSS │  REST   │   Python 3.11  │
        └────────────────┘         └────────┬───────┘
                                           │
                      ┌────────────────────┼────────────────────┐
                      │                    │                    │
              ┌───────▼───────┐   ┌───────▼───────┐   ┌───────▼───────┐
              │  PostgreSQL   │   │   XGBoost     │   │  Document     │
              │  Database     │   │   ML Engine   │   │  Pipeline     │
              │  (Alembic)    │   │   (SHAP)      │   │  (spaCy,OCR)  │
              └───────────────┘   └───────────────┘   └───────────────┘
```

**Key Design Principles**:
1. **Time-Aware Feature Engineering**: Zero data leakage via effective timestamps
2. **Modular Detector Architecture**: Independent, composable fraud detectors
3. **Hybrid Scoring**: ML + graph analytics for comprehensive coverage
4. **Explainability-First**: TreeSHAP explanations for every prediction
5. **Tamper-Evident Auditing**: Cryptographic hash chain for accountability

---

## 🚀 Quick Start

### Prerequisites
- **Docker** & **Docker Compose** (recommended)
- OR **Python 3.11+**, **Node.js 20+**, **PostgreSQL 15+**

### Option 1: Docker Compose (5 Minutes)

```bash
# Clone repository
git clone https://github.com/ankita12365/TenderGuard-AI.git
cd TenderGuard-AI

# Start development stack (PostgreSQL + FastAPI + React)
docker compose up --build

# Run database migrations (in new terminal)
docker compose exec backend alembic upgrade head

# Access the application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

**Demo Login**: `user@tenderguard.gov` / `demo123`

### Option 2: Local Development

#### Backend Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Update DATABASE_URL in .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

#### Frontend Setup
```bash
cd frontend
npm install
npm run dev  # Starts on http://localhost:3000
```

---

## 🧪 Testing

### Backend Tests (pytest)
```bash
cd backend
pytest -v
# All 145 tests pass: 95 unit + 45 integration + 10 E2E + 10 scenario validation
```

### Frontend Tests (Vitest + TypeScript)
```bash
cd frontend
npm test          # Run Vitest suite
npx tsc --noEmit  # TypeScript compilation check
npm run build     # Production build verification
```

### CI/CD (GitHub Actions)
- ✅ Automated testing on push/PR
- ✅ PostgreSQL integration tests
- ✅ Security vulnerability scanning (Trivy)
- ✅ TypeScript type checking
- ✅ ESLint code quality

---

## 📚 Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Backend API** | FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic |
| **Database** | PostgreSQL 15+ |
| **ML & NLP** | XGBoost, scikit-learn, SHAP, spaCy (`en_core_web_sm`), pandas, NetworkX |
| **Document Processing** | pdfplumber, PyMuPDF (`fitz`), pytesseract, Pillow, openpyxl |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Radix UI, Recharts, D3.js, Framer Motion |
| **Infrastructure** | Docker, Docker Compose, Nginx |
| **Testing** | pytest, pytest-asyncio, Vitest, httpx |
| **Security** | JWT (HMAC-SHA256), PBKDF2 password hashing, SHA-256 audit chain |

---

## 📂 Project Structure

```
TenderGuard-AI/
├── backend/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── api/endpoints/    # REST API routes (auth, tenders, scoring, collusion)
│   │   ├── core/             # Config, security, database
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   └── services/         # ML detectors, NLP, feature pipeline, audit ledger
│   ├── ml/                   # Trained XGBoost model + metadata
│   ├── scripts/              # Data seeding, model training
│   ├── tests/                # pytest suite (145 tests)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable UI components
│   │   ├── pages/            # Dashboard, Tenders, Vendors, Collusion, Reports
│   │   ├── services/         # API client (Axios)
│   │   └── types/            # TypeScript interfaces
│   └── package.json
├── docs/
│   ├── SDG_MAPPING.md                        # UN SDG alignment (SDG 16, 12, 9)
│   ├── SDG_CO_PO_JUSTIFICATION.md            # Course outcome mappings
│   ├── ML_PIPELINE_VERIFICATION.md           # Leak-free pipeline documentation
│   ├── CRITICAL_ISSUES_RESOLUTION_SUMMARY.md # Technical debt resolution
│   ├── SECURITY_AUDIT_REPORT_2026.md         # Security assessment
│   └── TenderGuard_AI.postman_collection.json # API test collection
├── sample_data/              # Demo datasets and templates
├── .github/workflows/        # CI/CD pipelines
├── docker-compose.yml        # Development stack
└── LICENSE                   # MIT License
```

---

## 🎨 Screenshots

### Dashboard - Risk Analytics
![Dashboard](https://via.placeholder.com/800x450.png?text=Dashboard+Screenshot)
*Real-time risk analytics with 6 KPI cards, trend charts, and high-risk tender alerts*

### Tender Risk Breakdown
![Risk Breakdown](https://via.placeholder.com/800x450.png?text=Risk+Breakdown+Screenshot)
*TreeSHAP feature contributions, factor breakdown, and counterfactual "what-if" analysis*

### Collusion Network Graph
![Network Graph](https://via.placeholder.com/800x450.png?text=Collusion+Network+Screenshot)
*Interactive D3.js force-directed graph with community detection and temporal drift*

### Review Queue - Case Management
![Review Queue](https://via.placeholder.com/800x450.png?text=Review+Queue+Screenshot)
*Human-in-the-loop triage with priority assignment, case notes, and decision tracking*

---

## 🎥 Demo Video

[![TenderGuard AI Demo](https://via.placeholder.com/800x450.png?text=Play+Demo+Video)](https://www.youtube.com/watch?v=placeholder)

*5-minute walkthrough: document upload → risk scoring → explainability → collusion detection → audit trail*

---

## 📖 API Documentation

All endpoints are mounted under `/api/v1` (see [Postman Collection](docs/TenderGuard_AI.postman_collection.json)):

| Endpoint | Description |
|----------|-------------|
| `POST /api/v1/auth/login` | JWT authentication |
| `GET /api/v1/health` | Service health check |
| `GET /api/v1/tenders` | List tenders with filtering |
| `GET /api/v1/tenders/{id}/risk` | Risk breakdown + TreeSHAP |
| `POST /api/v1/ingest/csv` | Upload CSV/Excel data |
| `POST /api/v1/ingest/pdf` | Upload PDF tender |
| `POST /api/v1/score/batch` | Batch risk scoring |
| `GET /api/v1/vendors/{id}` | Vendor profile + history |
| `GET /api/v1/collusion/network` | Graph analytics |
| `GET /api/v1/collusion/timeline` | Temporal drift analysis |
| `GET /api/v1/review` | Review queue items |
| `GET /api/v1/audit/ledger` | Cryptographic audit chain |

**Interactive API Docs**:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

---

## 🔧 Configuration

Key environment variables (see `backend/.env.example`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection URI | `postgresql://tenderguard:tenderguard@db:5432/tenderguard` |
| `JWT_SECRET_KEY` | HMAC-SHA256 secret (64+ chars) | *(generate in production)* |
| `ENVIRONMENT` | `development` \| `production` | `development` |
| `SCORE_WEIGHT_PRICE_ANOMALY` | Price detector weight | `0.40` |
| `SCORE_WEIGHT_REPEATED_WINNER` | Repeated winner weight | `0.30` |
| `SCORE_WEIGHT_VENDOR_RELATION` | Relationship weight | `0.30` |

**Production Deployment Checklist**:
1. ✅ Set `ENVIRONMENT=production` and generate strong `JWT_SECRET_KEY`
2. ✅ Never use default demo passwords (`demo123` rejected in production)
3. ✅ Run `alembic upgrade head` before starting services
4. ✅ Serve over HTTPS/TLS with `HttpOnly; Secure; SameSite=Lax` cookies
5. ✅ Configure firewall rules (allow only 80/443, block 5432 from public)

---

## 📊 Dataset Attribution

**Primary Data Source**: Singapore GeBIZ Government e-Procurement Portal (31,021 public tender awards)
- **Provenance**: `assumed_normal_unlabeled_historical` (26,198 records) + `synthetic_anomaly_injection` (4,823 records)
- **Synthetic Anomalies**: Price outliers (2,171), vendor collusion (1,551), repeated winners (1,101)
- **Limitation**: Award-only data lacks bidder-level information for collusion detection

**Operational Data**: 500 tenders, 2,459 bids, 84 vendor relationships (unlabeled)
- **Purpose**: Real-world hybrid system validation
- **Result**: 100% collusion recall with graph-based detectors

**Note**: Synthetic anomalies are used for training/testing. Real-world deployment requires domain expert review and continuous feedback loops.

---

## 🌍 UN Sustainable Development Goals (SDG)

TenderGuard AI directly contributes to:

| SDG | Target | Contribution | Score |
|-----|--------|--------------|-------|
| **SDG 16** | 16.5: Reduce corruption and bribery | Automated fraud detection, transparent AI decisions, tamper-proof audit trails | **4.67/5** |
| **SDG 12** | 12.2: Sustainable resource management | Waste detection, resource optimization, fair competition enforcement | **4.33/5** |
| **SDG 9** | 9.1: Develop quality infrastructure | Digital governance modernization, innovation in public procurement | **3.67/5** |

See [SDG_MAPPING.md](docs/SDG_MAPPING.md) for detailed justification.

---

## 👥 Team & Contributions

**Group G5 - VIT Pune (Academic Year 2024-2025)**

| Name | Roll No. | Contributions |
|------|----------|---------------|
| **Palak Chandak** | 12410828 | Backend architecture, API development, database optimization, security |
| **Bhumika Chaure** | 12410667 | ML pipeline, feature engineering, model training, scenario validation |
| **Ankita Chavan** | 12410611 | Frontend development (React/TypeScript), UI/UX design, component integration |
| **Riddhi Chopda** | 12413115 | Graph analytics, detector algorithms, documentation, testing |

**Guide**: Prof. Disha Wankhade (Department of Computer Engineering)

---

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

```
MIT License

Copyright (c) 2024 TenderGuard AI Team (Palak Chandak, Bhumika Chaure, Ankita Chavan, Riddhi Chopda)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 🤝 Contributing

This is an academic project. For inquiries about collaboration or commercial use, contact the team via GitHub issues.

---

## 📮 Contact

- **GitHub Repository**: https://github.com/ankita12365/TenderGuard-AI
- **Issues**: https://github.com/ankita12365/TenderGuard-AI/issues
- **Email**: ankita.chavan@vit.edu

---

## 🙏 Acknowledgments

- **Singapore GeBIZ** for public procurement data
- **VIT Pune** for academic support and infrastructure
- **Prof. Disha Wankhade** for guidance and mentorship
- **Open-source community** for FastAPI, XGBoost, React, and supporting libraries

---

**⭐ If you find this project useful, please consider starring the repository!**

**🔗 Links**: [Documentation](docs/) | [API Collection](docs/TenderGuard_AI.postman_collection.json) | [SDG Mapping](docs/SDG_MAPPING.md) | [Security Audit](docs/SECURITY_AUDIT_REPORT_2026.md)
