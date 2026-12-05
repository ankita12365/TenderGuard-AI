  # TenderGuard AI — Implementation Plan
> Audit date: 2026-10-xx | Baseline tests: 112 passing

---

## Phase 1 Audit Findings

### Critical Issues (must fix before demo/submission)

#### ML-01 — TARGET LEAKAGE in train_models.py ⚠️ CONFIRMED
`generate_feature_matrix()` reads `df["anomaly_type"]` and `df["has_collusive_bidders"]`
directly to generate sub-scores. These are ground-truth fraud labels.
The model is trained on features derived from the answer it is trying to predict.
The resulting metrics (ROC-AUC 0.9997, F1 0.9952) are **invalid** — they reflect
memorisation of labels, not genuine detection capability.

Evidence: `np.where(anomaly == "price_outlier", np.random.uniform(62, 96, n), ...)`
This creates price_anomaly scores of 62–96 for price_outlier rows and low scores
for non-outlier rows, then trains the model on those synthetic features.

Fix required: Replace `generate_feature_matrix()` with actual detector calls
(`PriceAnomalyDetector`, `RepeatedWinnerDetector`, etc.) on the real bid/tender data.

#### ML-02 — collusion_emergence feature mismatch ⚠️ CONFIRMED
Training uses 7 features including `collusion_emergence`.
Live scoring (`score_tender` in scoring.py) only computes 6 features and does NOT
include `collusion_emergence`. The model receives a 6-element dict; the
`predict_composite_score` method fills missing keys with 0.0, so the model is
running inference on a different feature vector than it was trained on.

#### ML-03 — Feature values out of distribution during simulation ⚠️ CONFIRMED
`simulator.py` generates sub-scores (e.g. bid_rotation=88, vendor_relation=71)
but the trained model's training data has these values in the 0–45 range for
anomalies (confirmed by CSV inspection). Fixed in simulator but root cause is ML-01.

#### SEC-01 — Hardcoded JWT secret with insecure default ⚠️
`security.py`: `SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "tenderguard-ai-secure-jwt-hmac-sha256-key-2026")`
Production default is a known string in the repository.

#### SEC-02 — Hardcoded user accounts in auth.py
`_ACCOUNTS` dict is in source code. Should be DB-backed or at minimum
loaded from environment variables, not hardcoded with pre-computed hashes.

#### DATA-01 — labeled_dataset.csv contains training features alongside labels
The augment script writes detector sub-scores back into labeled_dataset.csv.
When train_models.py re-runs, it ignores the pre-computed columns and
regenerates them from labels (ML-01). The file format is inconsistent.

### Moderate Issues

#### INF-01 — scoring.py imports trained_model inside function body
`from app.services.trained_model import model_service` is inside `score_tender()`.
This works but is unusual; should be at module level.

#### INF-02 — No collusion_emergence detector in live pipeline
`collusion_graph.py` has a `get_emergence_score_for_vendor()` function.
`scoring.py` previously imported `collusion_engine` from collusion_graph.py
but that import was removed. The feature is now always 0 at inference.

#### INF-03 — Simulator random seed fixed regardless of params
Fixed in previous session (params-based seed).

#### TEST-01 — No integration tests for scoring pipeline
Unit tests cover detectors and validators. No test verifies that
`score_tender()` produces consistent output with known inputs.

#### TEST-02 — No model training consistency test
No test verifies that the trained model loads and produces the same
output for a fixed input vector across runs.

#### DOC-01 — model_metadata.json metrics are invalid due to ML-01
Must be regenerated after fixing target leakage.

### Minor Issues

#### UX-01 — ExaminerDemoBanner still present on some pages
#### UX-02 — Some pages use ExaminerHubModal with fabricated patent claims
#### INF-04 — requirements.txt includes celery/redis (removed from compose)

---

## Phase 2: ML Pipeline Fix — Task List

- [ ] 2.1 Rewrite `generate_feature_matrix()` to call actual detectors on DB data
- [ ] 2.2 Add `collusion_emergence` to live scoring pipeline (via collusion_graph service)
- [ ] 2.3 Verify feature name/order consistency between training and inference
- [ ] 2.4 Add Logistic Regression and Random Forest comparison
- [ ] 2.5 Retrain model, regenerate metadata with actual measured metrics
- [ ] 2.6 Add `test_scoring_consistency.py` integration test
- [ ] 2.7 Add `test_training_pipeline.py` consistency test

## Phase 3: Ingestion — Task List

- [ ] 3.1 Downloadable CSV templates endpoint
- [ ] 3.2 Column mapping support for non-standard headers
- [ ] 3.3 File preview before import
- [ ] 3.4 Persistent upload history (IngestHistory model)
- [ ] 3.5 Foreign key validation (vendor_id/tender_id resolution)
- [ ] 3.6 Downloadable quarantine report

## Phase 4: Sample Data — Task List

- [ ] 4.1 Create sample_data/templates/ CSV files
- [ ] 4.2 Create sample_data/demo/ Excel scenario files
- [ ] 4.3 Create expected_results.json
- [ ] 4.4 Download endpoints for templates

## Phase 5: Investigation — Task List

- [ ] 5.1 Case notes already implemented — verify works E2E
- [ ] 5.2 Add evidence quality indicators to factor breakdown
- [ ] 5.3 Add data completeness indicator to RiskAssessment response

## Phase 6: Graph Analytics — Already partially implemented
- [ ] 6.1 Verify Louvain community detection working
- [ ] 6.2 Add observed vs inferred relationship distinction

## Phase 7: Architecture — Partially done
- [ ] 7.1 Remove ExaminerDemoBanner from remaining pages
- [ ] 7.2 Rename blockchain → Tamper-Evident Audit Ledger in UI (DONE)

## Phase 8: Security — Task List

- [ ] 8.1 Move JWT_SECRET_KEY to required env var (no default)
- [ ] 8.2 Add login rate limiting
- [ ] 8.3 Validate file type and size on upload

## Phase 9: Testing — Task List

- [ ] 9.1 Add scoring integration test
- [ ] 9.2 Add auth/authz tests
- [ ] 9.3 Add CI workflow (.github/workflows/test.yml)

## Phase 10: Documentation — Task List

- [ ] 10.1 Update README with correct setup instructions
- [ ] 10.2 Document actual post-fix model metrics
- [ ] 10.3 Generate ER diagram

---

## Feature → API → DB Mapping

| Frontend Page | API Endpoints | DB Tables |
|---|---|---|
| Dashboard | GET /analytics/summary | tenders, risk_assessments, bids |
| Tender List | GET /tenders | tenders |
| Tender Detail | GET /tenders/{id}, GET /tenders/{id}/risk | tenders, risk_assessments, bids |
| Vendor Profile | GET /vendors/{id}, /bids, /relationships | vendors, bids, vendor_relationships |
| Collusion Network | GET /collusion/graph | vendor_relationships, bids |
| Risk Trends | GET /analytics/trends | risk_assessments, tenders |
| Upload | POST /ingest/csv, /ingest/excel, /ingest/pdf | tenders, vendors, bids, quarantine_records |
| Review Queue | GET /portal/review-queue | risk_assessments, tenders |
| Score | POST /score/{id}, /score/batch | risk_assessments, tenders |
| Simulator | POST /simulator/run | (in-memory only) |
| Audit Ledger | GET /audit/ledger | audit_logs |
| Contagion | GET /propagation/contagion | bids, tenders, risk_assessments |
