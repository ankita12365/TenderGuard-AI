# TenderGuard AI — Technical Documentation

**Version:** `v3.1-calibrated-leakage-free`  
**Stack:** React 18 · TypeScript · Vite · Tailwind CSS · FastAPI · PostgreSQL 16 · XGBoost · scikit-learn · spaCy · NetworkX · Docker

---

## 1. Problem Statement
Public procurement accounts for a substantial share of government expenditure and is vulnerable to bid rigging, cover bidding, bid rotation, price inflation, and shell-company collusion. Traditional manual post-award audits are slow, reactive, and struggle to detect multi-tender collusion networks across departments.

## 2. Proposed Solution
**TenderGuard AI** provides an end-to-end procurement risk intelligence and forensic audit workbench that:
1. Ingests structured (CSV, Excel, multi-sheet workbooks) and unstructured (PDF / scanned OCR) tender documents with row-level validation and quarantine.
2. Evaluates tenders using a calibrated, leakage-free XGBoost classifier paired with six domain-specific anomaly/collusion detectors and temporal co-bidding emergence.
3. Explains every risk score locally using exact TreeSHAP log-odds contributions, detector evidence, and counterfactual remediation levers.
4. Maps vendor–tender bipartite projections and corporate ties via Louvain community detection, Jaccard similarity, degree centrality, and BFS/DFS neighborhood exploration.
5. Persists investigation decisions and audit events on a SHA-256 backward-linked tamper-evident audit ledger.

---

## 3. System Architecture

```mermaid
flowchart TD
    UI["React + TypeScript SPA (Vite)"] -->|"JWT Bearer / REST JSON"| API["FastAPI Backend (/api/v1)"]
    API -->|"SQLAlchemy 2.0 + Alembic"| DB[("PostgreSQL 16")]
    API -->|"Inference & TreeSHAP"| ML["Calibrated XGBoost + 6 Detectors"]
    API -->|"Entity Extraction"| NLP["spaCy en_core_web_sm + PDF/OCR"]
    API -->|"Graph Analytics"| NX["NetworkX Bipartite + Louvain + BFS/DFS"]
    API -->|"SHA-256 Hash Chain"| AUD["Tamper-Evident Audit Ledger"]
    API -->|"ReportLab"| PDF["Forensic PDF Dossiers"]
```

---

## 4. Database ER Diagram

```mermaid
erDiagram
    USERS {
        int id PK
        string email UK
        string name
        string role
        string password_hash
        bool is_active
    }
    TENDERS {
        int id PK
        string title
        string department
        float estimated_value
        string currency
        datetime published_date
        datetime deadline
        string category
        string status
        string source
        float risk_score
    }
    VENDORS {
        int id PK
        string name
        string registration_number UK
        text directors
        string source
    }
    BIDS {
        int id PK
        int tender_id FK
        int vendor_id FK
        float bid_amount
        bool is_winner
        string source
    }
    VENDOR_RELATIONSHIPS {
        int id PK
        int vendor_a_id FK
        int vendor_b_id FK
        string relationship_type
        float confidence_score
        date first_observed
        date last_observed
    }
    RISK_ASSESSMENTS {
        int id PK
        int tender_id FK
        float risk_score
        string risk_category
        string model_version
        text explanation_json
        string review_status
        string priority
        string assigned_to
    }
    QUARANTINE_RECORDS {
        int id PK
        string source_file
        string entity_type
        text raw_data
        string reason
        string status
    }
    INGEST_JOBS {
        int id PK
        string batch_id UK
        string filename
        string file_hash
        string status
        float progress_pct
    }
    AUDIT_LOGS {
        int id PK
        string action
        string entity_type
        int entity_id
        string actor
        string previous_hash
        string current_hash
    }

    TENDERS ||--o{ BIDS : receives
    VENDORS ||--o{ BIDS : submits
    VENDORS ||--o{ VENDOR_RELATIONSHIPS : links
    TENDERS ||--o{ RISK_ASSESSMENTS : evaluated_by
```

---

## 5. Data Flow Diagram

```mermaid
flowchart LR
    Upload["CSV / Excel / Multi-Sheet / PDF"] -->|"Magic bytes + 25MB + Formula Sanitizer"| Preview["Preview & Column Mapping"]
    Preview -->|"Valid rows (provenance tagged)"| DB[("PostgreSQL")]
    Preview -->|"Invalid / Unresolved FK rows"| Quar["Quarantine Queue & CSV Export"]
    Quar -->|"Manual Fix & Re-Ingest"| DB
    DB -->|"Time-aware history (<= published_date)"| Scoring["Feature Pipeline + 6 Detectors + Calibrated XGBoost"]
    Scoring -->|"RiskAssessment + TreeSHAP + Completeness"| Queue["Investigation Queue & Forensic PDF"]
    Queue -->|"Case Decision"| Ledger["SHA-256 Audit Ledger"]
```

---

## 6. API Documentation
All endpoints are mounted under `/api/v1` (interactive OpenAPI at `/docs`). Protected routes require `Authorization: Bearer <jwt>`.

| Group | Key Endpoints | Auth |
| --- | --- | --- |
| **Auth** | `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`, `GET/POST /auth/users` | Login public; others JWT |
| **Health** | `GET /health`, `GET /health/db` | Public |
| **Tenders & Scoring** | `GET/POST/PATCH /tenders`, `POST /score/{id}`, `POST /score/batch`, `GET /tenders/{id}/risk`, `GET /tenders/{id}/counterfactual`, `POST /score/what-if`, `GET /score/model-metadata` | JWT (`admin` for writes/scoring) |
| **Ingestion** | `POST /ingest/preview`, `POST /ingest/csv`, `POST /ingest/excel`, `POST /ingest/pdf/preview`, `POST /ingest/pdf`, `GET /ingest/jobs/{batch_id}`, `POST /ingest/jobs/{batch_id}/rollback`, `GET /ingest/templates/{sheet}`, `GET /ingest/demo-files` | JWT |
| **Quarantine** | `GET /quarantine`, `GET /quarantine/export`, `PATCH /quarantine/{id}`, `POST /quarantine/{id}/resolve` | JWT |
| **Investigation & Reports** | `GET /review/queue`, `PATCH /tenders/{id}/review`, `GET/PATCH /tenders/{id}/notes`, `GET /reports/tender/{id}/pdf` | JWT |
| **Graph & Analytics** | `GET /collusion/graph`, `GET /collusion/explore`, `GET /propagation/contagion`, `GET /analytics/summary`, `POST /simulator/run` | JWT |
| **Audit Ledger** | `GET /audit/ledger`, `POST /audit/verify`, `POST /audit/simulate-tamper`, `POST /audit/repair` | JWT (`admin` for tamper/repair) |

---

## 7. Machine Learning Methodology
- **Shared Feature Pipeline (`app/services/feature_pipeline.py`)**: Both `scripts/train_models.py` and `app/services/scoring.py` compute the exact same 7 label-free features (`price_anomaly_zscore`, `price_spread_ratio`, `bid_count_norm`, `min_ratio`, `bid_tightness`, `win_rate_dept`, `repeated_winner_flag`).
- **Time-Aware Computation**: Category price medians/stds and departmental vendor win rates are computed strictly from tenders with `published_date < t.published_date` (no future-row leakage, no label access).
- **Chronological Date-Grouped Split**: 31,021 records split chronologically into Train (`21,723`), Validation (`4,663`), and Test (`4,635`), keeping same-date rows grouped.
- **Validation Probability Calibration**: `CalibratedClassifierCV(..., cv="prefit", method="isotonic")` fitted on the independent validation split reduced test Brier score from `0.0908` to `0.0499`.
- **Local Explainability**: Exact TreeSHAP log-odds contributions computed via XGBoost `pred_contribs=True` at both training (`shap_mean_abs`) and live inference (`shap_local`).
- **Insufficient-Data Guard**: Tenders with `< 2` bids or `< 40%` data completeness short-circuit with `insufficient_data` status instead of misleading predictions.

---

## 8. Algorithm Explanations
1. **Price Anomaly Detector**: `IsolationForest` (`contamination=0.10`) over category historical bids (`>= 6` samples) with z-score fallback (`< 6` samples).
2. **Repeated Winner Detector**: Departmental win concentration over a 50-tender sliding window (`min(win_rate^0.6 * 100, 100)`).
3. **Vendor Relationship Detector**: Weighted confidence scoring across observed corporate ties (`shared_bank_account`, `shared_director`, `shared_address`, `co_bid_history`).
4. **Bid Rotation Detector**: Periodicity (`2..5` cycles), top-3 cohort concentration, and Markov transition analysis over prior department awards.
5. **Cover Bidding Detector**: Flags losing bids clustered `+0.4%` to `+6.0%` above the winning bid.
6. **Complementary Bidding Detector**: Flags symmetric bid pairs within `<= 1.5%` spread.
7. **Graph Analytics**: Vendor–tender bipartite projection, true Jaccard similarity `|T_a ∩ T_b| / |T_a ∪ T_b|`, Louvain modularity communities, degree centrality, temporal co-bid acceleration, and BFS/DFS subgraph traversal.
8. **Tamper-Evident Audit Ledger**: Backward-linked SHA-256 chain (`SHA256(previous_hash|action|entity_type|entity_id|actor|detail|timestamp)`).

---

## 9. Dataset Provenance
- **Real Procurement Baseline**: `government-procurement-via-gebiz.csv` (31,021 Singapore GeBIZ tenders, `2015-01-02` to `2021-03-31`, `source="kaggle_real"`).
- **Synthetic Anomaly Scenarios**: Controlled synthetic injections (`price_outlier`: 2,171; `vendor_collusion`: 1,551; `repeated_winner`: 1,101) vs 26,198 clean records.
- **Live Provenance Separation**: User imports default to `source="user_upload"` (never silently tagged `"synthetic"`), with explicit support for `public_dataset`, `verified`, and `synthetic`.

---

## 10. Actual Experimental Results (`v3.1-calibrated-leakage-free`)

Measured on the held-out chronological test set (`n = 4,635`, fraud rate `12.86%`):

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | Brier Score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Logistic Regression** | 0.9441 | 1.0000 | 0.5654 | 0.7224 | 0.7439 | 0.6673 | 0.0846 |
| **Random Forest** | 0.9469 | 1.0000 | 0.5872 | 0.7400 | 0.8295 | 0.7163 | 0.0765 |
| **XGBoost (Calibrated Isotonic)** | **0.9469** | **1.0000** | **0.5872** | **0.7400** | **0.8253** | **0.6912** | **0.0499** |

- **XGBoost Test Confusion Matrix**: `TN = 4,039`, `FP = 0`, `FN = 246`, `TP = 350`.
- **Global TreeSHAP Mean |φ|**: `bid_tightness` (0.66368), `repeated_winner_flag` (0.38539), `price_spread_ratio` (0.19651), `win_rate_dept` (0.14031), `min_ratio` (0.06953), `bid_count_norm` (0.03827), `price_anomaly_zscore` (0.00949).
- **Leave-One-Out Ablation (ROC-AUC)**: Removing `bid_count_norm` caused the largest drop (`0.8131`), followed by `min_ratio` (`0.8174`) and `price_anomaly_zscore` (`0.8186`).

---

## 11. Security Implementation
- **Database-Backed Users**: `users` table (Alembic `0007`) with PBKDF2-HMAC-SHA256 (100,000 iterations, random 16-byte salt).
- **JWT Enforcement**: HMAC-SHA256 tokens; `JWT_SECRET_KEY` required in production (`ENVIRONMENT=production`).
- **API-Level RBAC**: `Depends(get_current_user)` on all protected read/write endpoints; `Depends(require_admin)` on scoring, rollback, tamper simulation, and ledger repair.
- **Rate Limiting**: Per-IP sliding window on `/auth/login` (10 attempts / 15 min) plus general API rate limiting.
- **Upload Hardening**: Streaming 25 MB cap, extension + magic-byte checks (`PK\x03\x04`, `%PDF-`, text CSV), filename sanitization, and CSV/spreadsheet formula-injection neutralization (`'=` prefix).
- **Audit Attribution**: Authenticated `current_user.sub` recorded on all uploads, reviews, scoring, and PDF exports; `verify_chain()` strictly recomputes every block hash.

---

## 12. Test Execution Results
- **Backend (`pytest -v`)**: **145 passed, 0 failed, 0 skipped** (auth, rate limiting, protected endpoints, ingestion preview/mapping/rollback/PDF, all 6 detectors, ML leakage/consistency, E2E scoring/investigation/PDF/audit/graph).
- **Frontend (`vitest run`)**: **5 passed, 0 failed**.
- **Frontend TypeScript & Build (`tsc --noEmit && npm run build`)**: **0 errors**, production bundle built cleanly.

---

## 13. Limitations and Future Scope
- **Recall on CSV-Only Corpus (58.72%)**: Because `labeled_dataset.csv` lacks corporate relationship edges (`vendor_relationships`), `vendor_collusion` rows without price/winner anomalies are not separable from bid stats alone; live scoring compensates by combining relational/graph detectors.
- **Single-Node Audit Chain**: `audit_logs` provides cryptographic tamper-evidence inside PostgreSQL rather than multi-organization distributed consensus.
- **In-Memory Rate Limiter**: Multi-worker deployments should back rate limiting with Redis.

---

## 14. Demonstration Procedure
1. Start the stack: `docker compose up --build -d` and run migrations: `docker compose exec backend alembic upgrade head`.
2. Open http://localhost:3000 → click **Launch Demo** on the intro page (or sign in at `/login` with `user@tenderguard.gov` / `demo123`).
3. Navigate to **Data Import Centre** (`/upload`):
   - Download `07_Vendor_Collusion.xlsx` or `09_Invalid_Records.xlsx` from the Demo Datasets bar.
   - Upload with target **Multi-Sheet Excel**, inspect the **Preview & Column Mapping**, and commit.
   - Upload `Sample_Tender_Document.pdf` with target **Tender PDF / OCR**, review field confidence & page references, and confirm.
4. Run **Batch Risk Audit**, inspect **Tender Intelligence** (`/tenders`), **Collusion Network** (`/collusion`, test BFS/DFS & observed vs inferred edges), **Investigation Queue** (`/review-queue`), **Forensic Reports** (`/reports`), **Model Studio** (`/model-studio`), and **Audit & Integrity** (`/integrity`).
