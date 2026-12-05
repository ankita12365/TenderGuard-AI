# TenderGuard AI — Sample Templates & Demonstration Datasets

All company names, registration numbers, emails, and tender references in `sample_data/` are **explicitly fictional** and designed for reproducible evaluation.

## Templates (`sample_data/templates/`)
- `tenders.csv` — Tender metadata import template
- `vendors.csv` — Vendor registry import template
- `bids.csv` — Bid submissions template (references existing `tender_id` / `vendor_id`)
- `vendor_relationships.csv` — Observed corporate relationship edges template
- `historical_awards.csv` — Historical contract awards template
- `TenderGuard_Procurement_Template.xlsx` — Complete multi-sheet workbook (`Tenders`, `Vendors`, `Bids`, `VendorRelationships`, `HistoricalAwards`)

## Demonstration Scenarios (`sample_data/demo/`)
1. `01_Normal_Competition.xlsx` — Healthy multi-bidder competition (`low` risk)
2. `02_Price_Anomaly.xlsx` — Severe underbid and extreme outlier (`high` risk)
3. `03_Repeated_Winner.xlsx` — 100% departmental award concentration (`high` risk)
4. `04_Bid_Rotation.xlsx` — Cyclical A-B-C-A-B-C winner rotation (`high` risk)
5. `05_Cover_Bidding.xlsx` — Losing bids tightly clustered above winner (`high` risk)
6. `06_Complementary_Bidding.xlsx` — Near-identical symmetric bid amounts (`high` risk)
7. `07_Vendor_Collusion.xlsx` — Shared director & registered address (`critical` risk)
8. `08_Mixed_Anomalies.xlsx` — Combined relationship, cover, and price signals (`critical` risk)
9. `09_Invalid_Records.xlsx` — Intentional validation errors & unresolved foreign keys (quarantined)
10. `10_Insufficient_Data.xlsx` — Single-bid incomplete tender (`insufficient_data`)
11. `Sample_Tender_Document.pdf` — Sample tender PDF for preview & OCR/NLP extraction testing
12. `expected_results.json` — Expected risk tiers and signals stored separately from model inputs
