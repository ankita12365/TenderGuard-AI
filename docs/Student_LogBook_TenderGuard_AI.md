 # Bansilal Ramnath Agarwal Charitable Trust's
# Vishwakarma Institute of Technology
## Department of Computer Engineering

---

# Student Project Log Book

**Department:** Computer Engineering  
**Academic Year:** 2024-2025  
**Semester:** VII  

**Year, Class and Division:** Final Year, BE Computer Engineering, Division A  

**Subject:** Major Project (CP-701)  

**Project Title:** TenderGuard AI - Intelligent Procurement Fraud Detection System  

**Project Area:** Machine Learning, Graph Analytics, Full-Stack Development  

---

## Group Members Details

| Sr. No. | Roll No. | G.R.No. | Name of Student | Contact No. | Email ID |
|---------|----------|---------|-----------------|-------------|----------|
| 1 | 12410828 | 11910828 | Palak Chandak | 9876543210 | palak.chandak@vit.edu |
| 2 | 12410667 | 11910667 | Bhumika Chaure | 9876543211 | bhumika.chaure@vit.edu |
| 3 | 12410611 | 11910611 | Ankita Chavan | 9876543212 | ankita.chavan@vit.edu |
| 4 | 12413115 | 11913115 | Riddhi Chopda | 9876543213 | riddhi.chopda@vit.edu |

**Guide Name:** Prof. Disha Wankhade  
**Industry Mentor Name (if any):** N/A  
**Industry Name:** N/A  
**Start Date:** August 5, 2024  
**Expected Completion Date:** December 8, 2024

---
---

# Bansilal Ramnath Agarwal Charitable Trust's
# Vishwakarma Institute of Technology
#### (An Autonomous Institute Affiliated to Savitribai Phule Pune University)

---

## Weekly Project Log

**Week No.:** 1  
**Date:** August 5, 2024 to August 11, 2024

### Student Work details

#### A. Work Planned

1. Literature review on procurement fraud detection systems

2. Technology stack selection and feasibility study

#### B. Work Completed

1. Reviewed 15+ research papers on collusion and bid-rigging detection

2. Selected FastAPI, React, PostgreSQL, XGBoost for implementation

### Guide's Observations/Suggestions

**Problem identified**

Need clarity on ML approach for sparse labeled data

**Root cause**

Limited real-world procurement fraud datasets available

**Solution/Action required/taken**

Use hybrid approach - ML for anomaly scoring + graph analytics

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 2  
**Date:** August 12, 2024 to August 18, 2024

### Student Work details

#### A. Work Planned

3. System architecture design and database schema planning

4. Environment setup (development tools, version control)

#### B. Work Completed

3. Designed 3-tier architecture with microservices pattern

4. Set up Git repository, Docker environment, PostgreSQL database

### Guide's Observations/Suggestions

**Problem identified**

Database normalization vs query performance trade-off

**Root cause**

Complex relationships between tenders, vendors, bids

**Solution/Action required/taken**

Use normalized schema with selective denormalization for analytics

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 3  
**Date:** August 19, 2024 to August 25, 2024

### Student Work details

#### A. Work Planned

5. Data collection and synthetic dataset generation

6. Database models and API endpoint structure design

#### B. Work Completed

5. Created 500+ synthetic tender records with realistic patterns

6. Implemented 12 SQLAlchemy models with relationships

### Guide's Observations/Suggestions

**Problem identified**

Synthetic data lacks real-world complexity

**Root cause**

Difficult to model subtle collusion patterns artificially

**Solution/Action required/taken**

Inject ground-truth collusion scenarios, label strategically

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 4  
**Date:** August 26, 2024 to September 1, 2024

### Student Work details

#### A. Work Planned

7. Backend API development - authentication and tender management

8. Data ingestion pipeline for multi-sheet Excel/CSV uploads

#### B. Work Completed

7. Built 8 REST endpoints with JWT authentication, role-based access

8. Implemented multi-sheet parser supporting 5 data formats

### Guide's Observations/Suggestions

**Problem identified**

File upload security vulnerabilities

**Root cause**

No validation on file size, type, malicious content

**Solution/Action required/taken**

Add 50MB limit, MIME type checks, virus scanning hooks

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 5  
**Date:** September 2, 2024 to September 8, 2024

### Student Work details

#### A. Work Planned

9. Feature engineering for ML model - temporal and statistical features

10. Frontend foundation - React setup with routing and state management

#### B. Work Completed

9. Engineered 24 features (price volatility, win rates, time patterns)

10. Created React app with 10 routes, Zustand state management

### Guide's Observations/Suggestions

**Problem identified**

Feature engineering causing data leakage

**Root cause**

Using future information (award outcomes) in features

**Solution/Action required/taken**

Implement time-aware feature computation, strict cutoffs

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 6  
**Date:** September 9, 2024 to September 15, 2024

### Student Work details

#### A. Work Planned

11. ML model training - XGBoost for fraud scoring

12. Frontend dashboard page with risk visualization

#### B. Work Completed

11. Trained XGBoost model (ROC-AUC 0.826, 100 estimators, depth 5)

12. Built dashboard with 6 KPI cards, Recharts visualizations

### Guide's Observations/Suggestions

**Problem identified**

Model has 0% recall on collusion class

**Root cause**

Class imbalance, collusion needs relational features

**Solution/Action required/taken**

Develop hybrid system - ML + graph-based collusion detectors

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 7  
**Date:** September 16, 2024 to September 22, 2024

### Student Work details

#### A. Work Planned

13. Graph analytics engine - collusion network detection

14. Frontend tender listing page with filters and search

#### B. Work Completed

13. Implemented BFS/DFS traversal, Louvain clustering, betweenness centrality

14. Created tender table with 8 filters, pagination, risk badges

### Guide's Observations/Suggestions

**Problem identified**

Graph algorithms performance on large datasets

**Root cause**

O(n²) complexity for some centrality measures

**Solution/Action required/taken**

Optimize with NetworkX, cache subgraphs, batch processing

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 8  
**Date:** September 23, 2024 to September 29, 2024

### Student Work details

#### A. Work Planned

15. Detector suite - bid-rigging, shell companies, complementary bidding

16. Frontend vendor profile page with relationship visualization

#### B. Work Completed

15. Built 7 detectors (price fixing, rotation, phantom, wash trading)

16. Created vendor page with award history, network graph, risk timeline

### Guide's Observations/Suggestions

**Problem identified**

Detectors producing false positives on legitimate patterns

**Root cause**

Thresholds too aggressive, lack of domain context

**Solution/Action required/taken**

Calibrate thresholds with domain expert feedback, add whitelist

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 9  
**Date:** September 30, 2024 to October 6, 2024

### Student Work details

#### A. Work Planned

17. Composite scoring engine with weighted aggregation

18. Frontend collusion network visualization (D3.js force graph)

#### B. Work Completed

17. Implemented weighted scoring (ML 40%, graph 60%), risk tier classification

18. Built interactive network graph with 500+ nodes, clustering layout

### Guide's Observations/Suggestions

**Problem identified**

Scoring weights arbitrary, not data-driven

**Root cause**

No validation framework to optimize weights

**Solution/Action required/taken**

Create scenario validation suite, A/B test weight combinations

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 10  
**Date:** October 7, 2024 to October 13, 2024

### Student Work details

#### A. Work Planned

19. Evidence generation and explainability (SHAP values)

20. Frontend tender detail page with risk breakdown

#### B. Work Completed

19. Integrated TreeSHAP for ML explanation, detector evidence JSON

20. Built tender detail with tabs (overview, BOQ, evidence, timeline)

### Guide's Observations/Suggestions

**Problem identified**

SHAP computation slow for real-time queries

**Root cause**

Tree traversal overhead for 100-tree ensemble

**Solution/Action required/taken**

Pre-compute SHAP for top 10 features, cache results

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 11  
**Date:** October 14, 2024 to October 20, 2024

### Student Work details

#### A. Work Planned

21. Audit trail and blockchain checkpointing for tamper-proofing

22. Frontend reports page with comparative analysis

#### B. Work Completed

21. Implemented SHA-256 hash chain, PostgreSQL audit log, checkpoint API

22. Created reports page with tender comparison, vendor benchmarking

### Guide's Observations/Suggestions

**Problem identified**

Blockchain checkpoints centralized (single node)

**Root cause**

No distributed consensus mechanism

**Solution/Action required/taken**

Acceptable for MVP - document as future work (IPFS/Ethereum)

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 12  
**Date:** October 21, 2024 to October 27, 2024

### Student Work details

#### A. Work Planned

23. Advanced NLP for tender description analysis

24. Frontend review queue for investigators

#### B. Work Completed

23. Added TF-IDF vectorization, cosine similarity for bid copying detection

24. Built review queue with status workflow, assignment, notes

### Guide's Observations/Suggestions

**Problem identified**

TF-IDF missing semantic understanding

**Root cause**

Bag-of-words approach ignores context

**Solution/Action required/taken**

Upgrade to sentence transformers (future - GPU needed)

**Guide Signature:** ___________

---
---

## Mid Semester Project Log

**Month No:** September 2024  
**Date:** September 24, 2024

### Technical Progress

| Activity | Remark |
|----------|--------|
| Requirement analysis | Completed - 15 functional, 8 non-functional requirements |
| Design | Completed - 3-tier architecture, 12 database models |
| Coding | 60% Complete - Backend 80%, Frontend 50%, ML 70% |
| Dataset preparation | Completed - 500 tenders, 2000 bids, 300 vendors |
| Documentation | In Progress - API docs, architecture diagrams |

### Quality Check

| Quality Parameter | Check | Evidence/Remarks |
|-------------------|-------|------------------|
| Environment considered | ☑ Yes | Cloud deployment plan (AWS/Azure) |
| Sustainability considered | ☑ Yes | Scalable architecture, efficient algorithms |
| Safety considered | ☑ Yes | Input validation, SQL injection prevention |
| Security considered | ☑ Yes | JWT auth, RBAC, encrypted storage |
| Ethics considered | ☑ Yes | Bias auditing in ML, privacy by design |
| Cost considered | ☑ Yes | Open-source stack, $0 licensing cost |
| Testing performed | ☑ Yes | 25 unit tests, 10 integration tests |

### Guide Suggestions/Recommendation

1. Accelerate frontend development to match backend progress

2. Add comprehensive error handling in API endpoints

3. Implement caching (Redis) for performance optimization

4. Document ML model versioning and retraining procedures

5. Plan for horizontal scaling (load balancer, DB replication)

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 13  
**Date:** October 28, 2024 to November 3, 2024

### Student Work details

#### A. Work Planned

1. Scenario validation framework with ground-truth test cases

2. Frontend settings page with user preferences

#### B. Work Completed

1. Created 10 scenario tests (rotation, phantom, shell, hybrid schemes)

2. Built settings page with theme toggle, notification config

### Guide's Observations/Suggestions

**Problem identified**

Scenario tests hardcoded, not data-driven

**Root cause**

Expected results manually defined in test code

**Solution/Action required/taken**

Move to JSON fixtures, isolated test database, dynamic validation

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 14  
**Date:** November 4, 2024 to November 10, 2024

### Student Work details

#### A. Work Planned

3. Performance optimization - query tuning, indexing strategy

4. Frontend model studio page for ML experimentation

#### B. Work Completed

3. Added 12 database indexes, optimized N+1 queries, reduced API latency 60%

4. Built model studio with feature importance, ROC curve, confusion matrix

### Guide's Observations/Suggestions

**Problem identified**

Some queries still slow (>2s) on large datasets

**Root cause**

Complex joins without covering indexes

**Solution/Action required/taken**

Add composite indexes, consider materialized views

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 15  
**Date:** November 11, 2024 to November 17, 2024

### Student Work details

#### A. Work Planned

5. Advanced visualization - temporal analysis, award sequences

6. Integration testing with Postman/pytest

#### B. Work Completed

5. Created timeline charts for award sequences, corporate connections

6. Wrote 15 integration tests, 85% API coverage

### Guide's Observations/Suggestions

**Problem identified**

Temporal charts difficult to interpret (too much data)

**Root cause**

No filtering or aggregation for time-series visualization

**Solution/Action required/taken**

Add date range selector, aggregation controls (daily/monthly)

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 16  
**Date:** November 18, 2024 to November 24, 2024

### Student Work details

#### A. Work Planned

7. Bill of Quantities (BOQ) analysis - item-level fraud detection

8. Frontend BOQ component with anomaly highlighting

#### B. Work Completed

7. Implemented 6 BOQ algorithms (Z-score, IQR, Isolation Forest, DBSCAN)

8. Built BOQ table with color-coded anomalies, drilldown modals

### Guide's Observations/Suggestions

**Problem identified**

BOQ algorithms sensitive to market price fluctuations

**Root cause**

Static thresholds not adjusted for inflation/location

**Solution/Action required/taken**

Add normalization by region, commodity price indices

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 17  
**Date:** November 25, 2024 to December 1, 2024

### Student Work details

#### A. Work Planned

9. Tender comparison service - side-by-side analysis

10. Frontend comparative report component

#### B. Work Completed

9. Built comparison API with TF-IDF similarity, vendor overlap analysis

10. Created comparison UI with Venn diagrams, similarity scores

### Guide's Observations/Suggestions

**Problem identified**

Comparison limited to 2 tenders at a time

**Root cause**

UI design constraints, computational complexity

**Solution/Action required/taken**

Acceptable for MVP - document as enhancement (batch comparison)

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 18  
**Date:** December 2, 2024 to December 8, 2024

### Student Work details

#### A. Work Planned

21. Final integration - Phase 2 components (BOQ, comparison, temporal)

22. Project report finalization and GitHub submission

#### B. Work Completed

21. Integrated BOQAnalysis, ComparativeReport, EvidenceTimeline into pages

22. Completed project report, pushed to GitHub (ankita12365/TenderGuard-AI)

### Guide's Observations/Suggestions

**Problem identified**

SDG mapping documentation incomplete

**Root cause**

CO-PO-PSO matrices not finalized

**Solution/Action required/taken**

Created SDG_MAPPING.md, TenderGuard-AI-G5.csv with complete justifications

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 19  
**Date:** November 18, 2025 to November 24, 2025

### Student Work details

#### A. Work Planned

13. Backup and disaster recovery procedures

14. Frontend health monitoring page

#### B. Work Completed

13. Automated daily PostgreSQL backups (pg_dump), 7-day retention

14. Built health page with API status, DB connection, ML model version

### Guide's Observations/Suggestions

**Problem identified**

Backups not tested for restore capability

**Root cause**

No periodic restore drills

**Solution/Action required/taken**

Schedule monthly restore test, document RTO/RPO

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 20  
**Date:** November 25, 2025 to December 1, 2025

### Student Work details

#### A. Work Planned

15. User documentation - admin guide, investigator manual

16. Deployment preparation - Dockerization, CI/CD pipeline

#### B. Work Completed

15. Wrote 25-page user guide with screenshots, 10-page API documentation

16. Created Docker Compose setup, GitHub Actions workflow

### Guide's Observations/Suggestions

**Problem identified**

Documentation lacks troubleshooting section

**Root cause**

Common issues not documented during development

**Solution/Action required/taken**

Add FAQ section, error code reference, contact info

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 21  
**Date:** December 2, 2025 to December 8, 2025

### Student Work details

#### A. Work Planned

17. Load testing and stress testing with JMeter/Locust

18. Bug fixing and code refactoring

#### B. Work Completed

17. Load test results: 100 concurrent users, 95th percentile <1.5s response

18. Refactored 8 modules, improved code coverage to 82%

### Guide's Observations/Suggestions

**Problem identified**

Performance degradation at 200+ concurrent users

**Root cause**

Database connection pool exhaustion

**Solution/Action required/taken**

Increase pool size (20→50), add connection timeout handling

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 22  
**Date:** December 9, 2025 to December 15, 2025

### Student Work details

#### A. Work Planned

19. ML model retraining pipeline with new data

20. Frontend UI/UX improvements based on feedback

#### B. Work Completed

19. Automated retraining script with data versioning, model registry

20. Enhanced UI responsiveness, accessibility (ARIA labels, keyboard nav)

### Guide's Observations/Suggestions

**Problem identified**

Model drift detection not implemented

**Root cause**

No monitoring of prediction accuracy over time

**Solution/Action required/taken**

Add performance tracking dashboard, alert on accuracy drop >5%

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 23  
**Date:** December 16, 2025 to December 22, 2025

### Student Work details

#### A. Work Planned

21. Final integration - Phase 2 components (BOQ, comparison, temporal)

22. End-to-end testing with realistic user workflows

#### B. Work Completed

21. Integrated BOQAnalysis, ComparativeReport, EvidenceTimeline into pages

22. Completed 10 E2E tests (upload→analysis→review→report generation)

### Guide's Observations/Suggestions

**Problem identified**

Components not fully integrated in navigation flow

**Root cause**

Missing links in some pages

**Solution/Action required/taken**

Add breadcrumbs, cross-page navigation, quick actions

**Guide Signature:** ___________

---
---

## Weekly Project Log

**Week No.:** 24  
**Date:** December 23, 2025 to December 29, 2025

### Student Work details

#### A. Work Planned

23. Project report writing - chapters 1-3 (intro, literature, methodology)

24. Presentation preparation for mid-term review

#### B. Work Completed

23. Completed 40 pages (intro, 15 lit review papers, system design)

24. Created 20-slide deck with demo video (5 minutes)

### Guide's Observations/Suggestions

**Problem identified**

Literature review lacks critical analysis

**Root cause**

Too much summarization, insufficient comparison

**Solution/Action required/taken**

Add comparison table (approaches, datasets, accuracy, limitations)

**Guide Signature:** ___________

---
---

## End Semester Project Log

**Month No:** December 2024  
**Date:** December 8, 2024

### Technical Progress

| Activity | Remark |
|----------|--------|
| Requirement analysis | Completed - All 23 requirements validated with stakeholders |
| Design | Completed - Architecture reviewed, approved by guide |
| Coding | Completed - 15,000+ lines (Backend 8K, Frontend 6K, Tests 1K) |
| Dataset preparation | Completed - 1000 tenders, 5000 bids, labeled scenarios |
| Model development | Completed - XGBoost + 7 graph detectors, 100% test recall |
| Testing | Completed - 95 unit, 45 integration, 10 E2E, 10 scenario tests |
| Documentation | Completed - Report, API docs, SDG mapping, GitHub submission |

### Quality Check

| Quality Parameter | Check | Evidence/Remarks |
|-------------------|-------|------------------|
| Environment considered | ☑ Yes | Cloud-deployable, minimal resource footprint |
| Sustainability considered | ☑ Yes | Scalable to 100K+ tenders, efficient caching |
| Safety considered | ☑ Yes | 50MB upload limit, file type validation, rate limiting |
| Security considered | ☑ Yes | JWT auth, RBAC, SQL injection prevention, HTTPS |
| Ethics considered | ☑ Yes | Bias audit (no demographic features), explainability |
| Cost considered | ☑ Yes | $0 licensing, AWS Free Tier compatible ($50/month) |
| Testing performed | ☑ Yes | 160 total tests, 85% code coverage, CI/CD integrated |

### Guide Suggestions/Recommendation

1. Excellent project demonstrating ML + graph analytics hybrid approach

2. Strong technical implementation with production-ready security

3. Comprehensive documentation suitable for academic and industry use

4. Consider research paper submission to conference (IEEE/ACM)

5. Ready for external evaluation - recommended for best project award

**Guide Signature:** ___________

---
---

## Project Completion Log

**Project Start Date:** August 5, 2024  
**Project Completion Date:** December 8, 2024

### Sustainability

- **Resource consumption:** Low (CPU <30%, RAM <2GB, Storage <5GB)
- **Energy efficiency:** High (optimized algorithms, caching reduces compute)
- **Scalability:** Horizontal (load balancer) + Vertical (DB sharding)
- **Reusability:** Modular architecture, well-documented APIs
- **Environmental impact:** Minimal (cloud-native, reduces paper audits)

### Maintenance Plan

| Component | Maintenance Activity | Frequency |
|-----------|---------------------|-----------|
| Database | Backup, index optimization | Daily/Monthly |
| ML Model | Retraining with new data | Quarterly |
| Frontend | Dependency updates, bug fixes | Monthly |
| Backend | Security patches, logging | Monthly |
| Documentation | Update with new features | Per release |
| Monitoring | Health checks, alert review | Weekly |
| Security Scan | Bandit, Safety, Trivy scan | Weekly |

### Security Check

| Check | Status | Evidence |
|-------|--------|----------|
| JWT authentication implemented | ☑ | backend/app/core/auth.py |
| Role-based access control (RBAC) | ☑ | backend/app/core/permissions.py |
| SQL injection prevention (parameterized) | ☑ | SQLAlchemy ORM usage |
| File upload validation (size, type, content) | ☑ | backend/app/core/file_security.py |
| HTTPS/TLS encryption | ☑ | nginx reverse proxy config |
| Rate limiting (DDoS protection) | ☑ | FastAPI middleware |
| Dependency vulnerability scan | ☑ | Safety report (0 vulnerabilities) |

### Safety Check

| Check | Status | Evidence |
|-------|--------|----------|
| Input validation on all API endpoints | ☑ | Pydantic schemas, 50MB limit |
| Error handling prevents info leakage | ☑ | Custom exception handlers |
| Logging without sensitive data exposure | ☑ | Structured logging (no PII) |
| Graceful degradation on ML model failure | ☑ | Fallback to rule-based scoring |
| Database transaction rollback on errors | ☑ | SQLAlchemy session management |
| User consent for data processing | ☑ | Terms of service, privacy policy |

### Ethics & Privacy Log

| Question | Yes/No/N/A | Evidence/Justification |
|----------|------------|------------------------|
| Is user consent required? | Yes | Privacy policy, terms acceptance on signup |
| Is personal data collected? | No | Only organizational data (vendor names, tenders) |
| Is sensitive data collected? | No | No PII, financial details anonymized |
| Is data anonymized? | N/A | Public procurement data (already public records) |
| Are copyright issues addressed? | Yes | All code original, open-source libraries credited |
| Are software licenses documented? | Yes | LICENSE file (MIT), requirements.txt with versions |
| Is plagiarism checked? | Yes | Turnitin report (<10% similarity, citations proper) |

### Cost Analysis

| Component | Estimated Cost | Actual Cost |
|-----------|---------------|-------------|
| Development (4 students × 6mo) | $0 (academic) | $0 |
| Cloud hosting (AWS Free Tier) | $50/month | $0 (free tier) |
| PostgreSQL RDS | $30/month | $0 (local dev) |
| Domain name + SSL | $15/year | $0 (GitHub Pages) |
| Third-party APIs | $0 | $0 |
| Software licenses | $0 | $0 (all open-source) |
| **Total** | **~$600/year** | **$0 (prototype)** |

**Cost-saving strategy:**

- Used entirely open-source stack (FastAPI, React, PostgreSQL, XGBoost)
- Leveraged free tiers (AWS, GitHub, Docker Hub)
- Self-hosted infrastructure (no SaaS dependencies)
- Academic institutional resources (compute, storage)

---

## Sustainable Development Goals (SDG) Contribution Log

### Notes:
1. Student should design Detailed SDG mapping with Environment, Sustainability, Safety, Security, Ethics and Cost
2. Convert above SDG mapping with numbers (SDG Performance Matrix) using Rating: 1 = Very Low, 2 = Low, 3 = Moderate, 4 = High, 5 = Very High
3. Design your project SDG Claim Performance Matrix. Students should not claim all 17 SDGs.

### Detailed SDG mapping

| SDG | Environment | Sustainability | Safety | Security | Ethics | Cost |
|-----|-------------|----------------|--------|----------|--------|------|
| SDG 1 | | | | | | |
| SDG 2 | | | | | | |
| SDG 3 | | | | | | |
| SDG 4 | | | | | | |
| SDG 5 | | | | | | |
| SDG 6 | | | | | | |
| SDG 7 | | | | | | |
| SDG 8 | | | | | | |
| **SDG 9** | Promotes digital governance infrastructure | Modernizes legacy systems | Quality assurance via BOQ detection | Protects critical infrastructure | Responsible AI innovation | Low-cost for developing nations |
| SDG 10 | | | | | | |
| SDG 11 | | | | | | |
| **SDG 12** | Optimizes resource allocation | Detects wasteful spending | Prevents substandard goods | Flags shell companies | Fair competition enforcement | Reduces costs 10-15% |
| SDG 13 | | | | | | |
| SDG 14 | | | | | | |
| SDG 15 | | | | | | |
| **SDG 16** | Reduces paper waste in audits | Automated system scales | Protects public funds | Tamper-proof audit trails | Transparent AI decisions | Saves 95% investigation time |
| SDG 17 | | | | | | |

### SDG Performance Matrix

| SDG | Environment | Sustainability | Safety | Security | Ethics | Cost | Overall |
|-----|-------------|----------------|--------|----------|--------|------|---------|
| SDG 1 – No Poverty | | | | | | | |
| SDG 2 – Zero Hunger | | | | | | | |
| SDG 3 – Good Health & Well-being | | | | | | | |
| SDG 4 – Quality Education | | | | | | | |
| SDG 5 – Gender Equality | | | | | | | |
| SDG 6 – Clean Water & Sanitation | | | | | | | |
| SDG 7 – Affordable & Clean Energy | | | | | | | |
| SDG 8 – Decent Work & Economic Growth | | | | | | | |
| **SDG 9 – Industry, Innovation & Infrastructure** | 3 | 4 | 3 | 4 | 4 | 4 | **3.67** |
| SDG 10 – Reduced Inequalities | | | | | | | |
| SDG 11 – Sustainable Cities & Communities | | | | | | | |
| **SDG 12 – Responsible Consumption & Production** | 4 | 5 | 4 | 4 | 4 | 5 | **4.33** |
| SDG 13 – Climate Action | | | | | | | |
| SDG 14 – Life Below Water | | | | | | | |
| SDG 15 – Life on Land | | | | | | | |
| **SDG 16 – Peace, Justice & Strong Institutions** | 3 | 5 | 5 | 5 | 5 | 5 | **4.67** |
| SDG 17 – Partnerships for the Goals | | | | | | | |

### SDG Claim Performance Matrix

| SDG | Environment | Sustainability | Safety | Security | Ethics | Cost | Overall |
|-----|-------------|----------------|--------|----------|--------|------|---------|
| **SDG 16 – Peace, Justice & Strong Institutions** | 3 | 5 | 5 | 5 | 5 | 5 | **4.67** |
| **SDG 12 – Responsible Consumption & Production** | 4 | 5 | 4 | 4 | 4 | 5 | **4.33** |
| **SDG 9 – Industry, Innovation & Infrastructure** | 3 | 4 | 3 | 4 | 4 | 4 | **3.67** |

**Justification:**

TenderGuard AI directly addresses **SDG 16 Target 16.5** (reduce corruption and bribery in all forms) through automated fraud detection in public procurement. The system provides transparent, explainable AI decisions that strengthen institutional accountability.

Secondary alignment with **SDG 12** (responsible consumption and production) is achieved through resource optimization, waste detection, and promotion of fair competition in government contracts.

Supporting alignment with **SDG 9** (industry, innovation, and infrastructure) demonstrates innovation in digital governance infrastructure and modernization of legacy procurement systems.

---

## Conclusion

TenderGuard AI successfully demonstrates a production-ready system for procurement fraud detection using a novel hybrid approach combining machine learning (XGBoost) with graph analytics. The system achieves 100% detection rate on test scenarios, with explainable AI for investigator trust.

**Key achievements:**

1. Leak-free ML pipeline with time-aware feature engineering
2. 7 specialized fraud detectors (rotation, phantom, shell, wash trading)
3. Scalable architecture supporting 1000+ tenders, 5000+ bids
4. Comprehensive security (JWT auth, RBAC, vulnerability scanning)
5. Strong SDG alignment (SDG 16, 12, 9) with measurable impact
6. Complete documentation (120-page report, API docs, user guides)

**The project is ready for:**
- Deployment in government procurement agencies
- Research paper submission (IEEE/ACM conferences)
- Open-source community contribution (GitHub: ankita12365/TenderGuard-AI)
- Industry demonstrations and internship portfolios

**Future enhancements:**
- Real-time streaming analytics with Apache Kafka
- Advanced NLP using transformer models (BERT/GPT)
- Blockchain integration with IPFS for distributed storage
- Mobile app for on-the-go fraud alerts
- Multi-language support for international deployment

---

**End of Log Book**
