#!/usr/bin/env python
"""
Generate all Phase 4 demonstration & template files for TenderGuard AI.

Outputs:
  sample_data/templates/
    - tenders.csv
    - vendors.csv
    - bids.csv
    - vendor_relationships.csv
    - historical_awards.csv
    - TenderGuard_Procurement_Template.xlsx
  sample_data/demo/
    - 01_Normal_Competition.xlsx
    - 02_Price_Anomaly.xlsx
    - 03_Repeated_Winner.xlsx
    - 04_Bid_Rotation.xlsx
    - 05_Cover_Bidding.xlsx
    - 06_Complementary_Bidding.xlsx
    - 07_Vendor_Collusion.xlsx
    - 08_Mixed_Anomalies.xlsx
    - 09_Invalid_Records.xlsx
    - 10_Insufficient_Data.xlsx
    - Sample_Tender_Document.pdf
    - expected_results.json
  sample_data/README.md
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT_ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/sample_data_out")
TPL_DIR = OUT_ROOT / "templates"
DEMO_DIR = OUT_ROOT / "demo"
TPL_DIR.mkdir(parents=True, exist_ok=True)
DEMO_DIR.mkdir(parents=True, exist_ok=True)

HEADER_FILL = PatternFill("solid", fgColor="1E3A8A")
WARN_FILL = PatternFill("solid", fgColor="FEF3C7")
DANGER_FILL = PatternFill("solid", fgColor="FEE2E2")
CLEAN_FILL = PatternFill("solid", fgColor="DCFCE7")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=10)
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _add_sheet(wb: Workbook, title: str, headers: list[str], rows: list[list], fills=None):
    ws = wb.create_sheet(title=title)
    ws.append(headers)
    for cell in ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    for idx, r in enumerate(rows):
        ws.append(r)
        fill = fills[idx] if fills and idx < len(fills) else None
        for cell in ws[idx + 2]:
            if fill:
                cell.fill = fill
            cell.border = THIN_BORDER
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col_letter].width = min(max_len + 4, 48)
    return ws


def _write_csv(path: Path, headers: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


# ── 1. Templates ─────────────────────────────────────────────────────────────

TENDER_HEADERS = ["tender_id", "title", "department", "estimated_value", "currency", "published_date", "deadline", "category", "description", "source_document_url", "status"]
VENDOR_HEADERS = ["vendor_id", "name", "registration_number", "address", "incorporation_date", "directors", "contact_email"]
BID_HEADERS = ["tender_id", "vendor_id", "vendor_name", "bid_amount", "submission_date", "is_winner", "technical_score", "financial_score"]
REL_HEADERS = ["vendor_a_id", "vendor_b_id", "relationship_type", "confidence_score", "first_observed", "last_observed"]
AWARD_HEADERS = ["tender_no", "title", "department", "category", "supplier_name", "registration_number", "awarded_amt", "currency", "award_date"]

TPL_TENDERS = [
    ["TND-TPL-001", "Fictional Regional Road Resurfacing", "Ministry of Public Works", 12000000, "USD", "2025-01-10", "2025-02-28", "construction", "Asphalt resurfacing of 45km regional arterial road.", "ref://TND-TPL-001", "open"],
]
TPL_VENDORS = [
    ["VEN-TPL-001", "Fictional Alpha Civil Corp", "REG-FICT-001", "101 Demo Park Rd", "2012-04-10", "Demo Director A", "bids@alpha-fictional.example"],
    ["VEN-TPL-002", "Fictional Beta Engineering Ltd", "REG-FICT-002", "202 Harbor Blvd", "2015-08-22", "Demo Director B", "tenders@beta-fictional.example"],
]
TPL_BIDS = [
    ["TND-TPL-001", "REG-FICT-001", "Fictional Alpha Civil Corp", 11650000, "2025-02-20", True, 89.0, 86.0],
    ["TND-TPL-001", "REG-FICT-002", "Fictional Beta Engineering Ltd", 12400000, "2025-02-21", False, 82.5, 78.0],
]
TPL_RELS = [
    ["REG-FICT-001", "REG-FICT-002", "co_bid_history", 0.45, "2023-06-01", "2025-02-21"],
]
TPL_AWARDS = [
    ["AWD-TPL-001", "Fictional Cloud Archive Migration", "Ministry of Digital Services", "it_services", "Fictional Gamma Cloud Pte Ltd", "REG-FICT-003", 540000, "SGD", "2024-09-12"],
]

_write_csv(TPL_DIR / "tenders.csv", TENDER_HEADERS, TPL_TENDERS)
_write_csv(TPL_DIR / "vendors.csv", VENDOR_HEADERS, TPL_VENDORS)
_write_csv(TPL_DIR / "bids.csv", BID_HEADERS, TPL_BIDS)
_write_csv(TPL_DIR / "vendor_relationships.csv", REL_HEADERS, TPL_RELS)
_write_csv(TPL_DIR / "historical_awards.csv", AWARD_HEADERS, TPL_AWARDS)

wb_tpl = Workbook()
wb_tpl.remove(wb_tpl.active)
_add_sheet(wb_tpl, "Tenders", TENDER_HEADERS, TPL_TENDERS)
_add_sheet(wb_tpl, "Vendors", VENDOR_HEADERS, TPL_VENDORS)
_add_sheet(wb_tpl, "Bids", BID_HEADERS, TPL_BIDS)
_add_sheet(wb_tpl, "VendorRelationships", REL_HEADERS, TPL_RELS)
_add_sheet(wb_tpl, "HistoricalAwards", AWARD_HEADERS, TPL_AWARDS)
wb_tpl.save(TPL_DIR / "TenderGuard_Procurement_Template.xlsx")


# ── 2. Ten Demo Scenarios ────────────────────────────────────────────────────

def _save_scenario(
    filename: str,
    tenders: list[list],
    vendors: list[list],
    bids: list[list],
    rels: list[list] = None,
    bid_fills=None,
):
    wb = Workbook()
    wb.remove(wb.active)
    _add_sheet(wb, "Tenders", TENDER_HEADERS, tenders)
    _add_sheet(wb, "Vendors", VENDOR_HEADERS, vendors)
    _add_sheet(wb, "Bids", BID_HEADERS, bids, fills=bid_fills)
    _add_sheet(wb, "VendorRelationships", REL_HEADERS, rels or [])
    wb.save(DEMO_DIR / filename)


expected: list[dict] = []

# 01 Normal Competition
_save_scenario(
    "01_Normal_Competition.xlsx",
    tenders=[["DEMO-01-T1", "Fictional River Bridge Rehabilitation", "Ministry of Infrastructure", 20000000, "USD", "2025-01-05", "2025-02-20", "construction", "Design and structural rehabilitation of 150m steel bridge.", "ref://DEMO-01-T1", "awarded"]],
    vendors=[
        ["DEMO-01-V1", "Fictional Cedar Bridges Ltd", "REG-D01-01", "11 Oak Ave", "2010-03-01", "Elena Vance", "bids@cedar-demo.example"],
        ["DEMO-01-V2", "Fictional Harbor Civil Inc", "REG-D01-02", "44 Dock Rd", "2012-07-14", "Marcus Cole", "bids@harbor-demo.example"],
        ["DEMO-01-V3", "Fictional Summit Builders", "REG-D01-03", "89 Ridge St", "2014-11-09", "Priya Nair", "bids@summit-demo.example"],
        ["DEMO-01-V4", "Fictional Valley Works Co", "REG-D01-04", "72 Plain Blvd", "2016-05-18", "Liam Brooks", "bids@valley-demo.example"],
    ],
    bids=[
        ["DEMO-01-T1", "REG-D01-01", "Fictional Cedar Bridges Ltd", 19200000, "2025-02-15", True, 88.0, 85.0],
        ["DEMO-01-T1", "REG-D01-02", "Fictional Harbor Civil Inc", 20900000, "2025-02-16", False, 84.0, 79.0],
        ["DEMO-01-T1", "REG-D01-03", "Fictional Summit Builders", 21800000, "2025-02-17", False, 80.5, 76.0],
        ["DEMO-01-T1", "REG-D01-04", "Fictional Valley Works Co", 22600000, "2025-02-18", False, 78.0, 72.5],
    ],
    bid_fills=[CLEAN_FILL, None, None, None],
)
expected.append({"file": "01_Normal_Competition.xlsx", "expected_risk": "low", "expected_signals": [], "notes": "Healthy 4-bidder spread (~18% range) with independent vendors."})

# 02 Price Anomaly
_save_scenario(
    "02_Price_Anomaly.xlsx",
    tenders=[["DEMO-02-T1", "Fictional Hospital Diagnostic MRI Supply", "Ministry of Health", 4500000, "USD", "2025-01-12", "2025-02-25", "healthcare", "Supply and commissioning of 3T MRI imaging system.", "ref://DEMO-02-T1", "awarded"]],
    vendors=[
        ["DEMO-02-V1", "Fictional MedCore Systems", "REG-D02-01", "5 Clinic Way", "2018-02-01", "Victor Hugo", "info@medcore-demo.example"],
        ["DEMO-02-V2", "Fictional BioTech Diagnostics", "REG-D02-02", "19 Science Dr", "2011-09-12", "Hannah Kim", "bids@biotech-demo.example"],
        ["DEMO-02-V3", "Fictional CareLine Equip", "REG-D02-03", "33 Lab St", "2013-04-20", "Omar Farooq", "sales@careline-demo.example"],
        ["DEMO-02-V4", "Fictional Apex Medical Ltd", "REG-D02-04", "78 Wellness Rd", "2009-12-03", "Clara Jensen", "rfp@apexmed-demo.example"],
    ],
    bids=[
        ["DEMO-02-T1", "REG-D02-01", "Fictional MedCore Systems", 950000, "2025-02-20", True, 74.0, 96.0],
        ["DEMO-02-T1", "REG-D02-02", "Fictional BioTech Diagnostics", 4600000, "2025-02-21", False, 87.0, 72.0],
        ["DEMO-02-T1", "REG-D02-03", "Fictional CareLine Equip", 4850000, "2025-02-22", False, 85.0, 69.0],
        ["DEMO-02-T1", "REG-D02-04", "Fictional Apex Medical Ltd", 14200000, "2025-02-23", False, 70.0, 40.0],
    ],
    bid_fills=[DANGER_FILL, None, None, DANGER_FILL],
)
expected.append({"file": "02_Price_Anomaly.xlsx", "expected_risk": "high", "expected_signals": ["price_anomaly"], "notes": "Severe underbid ($950k vs $4.5M estimate) and extreme outlier ($14.2M)."})

# 03 Repeated Winner
_save_scenario(
    "03_Repeated_Winner.xlsx",
    tenders=[
        [f"DEMO-03-T{i}", f"Fictional Municipal IT Maintenance Lot {i}", "Department of Digital Governance", 800000, "USD", f"2024-0{i}-01", f"2024-0{i}-25", "it_services", "Annual enterprise server maintenance.", f"ref://DEMO-03-T{i}", "awarded"]
        for i in range(1, 6)
    ],
    vendors=[
        ["DEMO-03-V1", "Fictional Monopoly Tech Pte", "REG-D03-01", "1 Tower Sq", "2019-01-10", "Arthur Pendelton", "bids@monopoly-demo.example"],
        ["DEMO-03-V2", "Fictional Silverline IT", "REG-D03-02", "18 Tech Park", "2014-05-12", "Nadia Cruz", "bids@silverline-demo.example"],
        ["DEMO-03-V3", "Fictional CloudPeak Corp", "REG-D03-03", "42 Server Ln", "2016-08-19", "Samir Patel", "bids@cloudpeak-demo.example"],
    ],
    bids=[
        row
        for i in range(1, 6)
        for row in [
            [f"DEMO-03-T{i}", "REG-D03-01", "Fictional Monopoly Tech Pte", 790000 + i * 2000, f"2024-0{i}-20", True, 90.0, 88.0],
            [f"DEMO-03-T{i}", "REG-D03-02", "Fictional Silverline IT", 890000 + i * 3000, f"2024-0{i}-21", False, 81.0, 76.0],
            [f"DEMO-03-T{i}", "REG-D03-03", "Fictional CloudPeak Corp", 930000 + i * 2500, f"2024-0{i}-22", False, 78.0, 72.0],
        ]
    ],
)
expected.append({"file": "03_Repeated_Winner.xlsx", "expected_risk": "high", "expected_signals": ["repeated_winner"], "notes": "Single vendor wins 5/5 consecutive departmental contracts (100% concentration)."})

# 04 Bid Rotation
rot_winners = ["REG-D04-01", "REG-D04-02", "REG-D04-03", "REG-D04-01", "REG-D04-02", "REG-D04-03"]
rot_names = {"REG-D04-01": "Fictional Orbit Roads", "REG-D04-02": "Fictional Meridian Paving", "REG-D04-03": "Fictional Axis Asphalt"}
rot_bids = []
for i, wreg in enumerate(rot_winners, 1):
    for reg, vname in rot_names.items():
        is_w = (reg == wreg)
        amt = 3100000 if is_w else 3650000 + (100000 if reg == "REG-D04-03" else 0)
        rot_bids.append([f"DEMO-04-T{i}", reg, vname, amt, f"2024-0{i}-18", is_w, 88.0 if is_w else 76.0, 86.0 if is_w else 71.0])
_save_scenario(
    "04_Bid_Rotation.xlsx",
    tenders=[[f"DEMO-04-T{i}", f"Fictional District Highway Package {i}", "Department of Highways", 3200000, "USD", f"2024-0{i}-01", f"2024-0{i}-25", "infrastructure", "Roadway surfacing contract.", f"ref://DEMO-04-T{i}", "awarded"] for i in range(1, 7)],
    vendors=[
        ["DEMO-04-V1", "Fictional Orbit Roads", "REG-D04-01", "9 Beltway", "2013-01-01", "Dir One", "a@orbit-demo.example"],
        ["DEMO-04-V2", "Fictional Meridian Paving", "REG-D04-02", "19 Beltway", "2013-02-01", "Dir Two", "b@meridian-demo.example"],
        ["DEMO-04-V3", "Fictional Axis Asphalt", "REG-D04-03", "29 Beltway", "2013-03-01", "Dir Three", "c@axis-demo.example"],
    ],
    bids=rot_bids,
)
expected.append({"file": "04_Bid_Rotation.xlsx", "expected_risk": "high", "expected_signals": ["bid_rotation"], "notes": "Strict A-B-C-A-B-C cyclical winning sequence across 6 tenders."})

# 05 Cover Bidding
_save_scenario(
    "05_Cover_Bidding.xlsx",
    tenders=[["DEMO-05-T1", "Fictional Smart Grid Substation Upgrade", "Department of Energy", 5000000, "USD", "2025-01-15", "2025-03-01", "infrastructure", "Substation switchgear replacement.", "ref://DEMO-05-T1", "awarded"]],
    vendors=[
        ["DEMO-05-V1", "Fictional VoltCore Engineering", "REG-D05-01", "3 Power Rd", "2014-05-01", "K. Menon", "bids@voltcore-demo.example"],
        ["DEMO-05-V2", "Fictional GridShadow Ltd", "REG-D05-02", "7 Power Rd", "2018-06-01", "T. Silva", "bids@gridshadow-demo.example"],
        ["DEMO-05-V3", "Fictional Phantom Electric", "REG-D05-03", "9 Power Rd", "2019-01-01", "R. Gupta", "bids@phantom-demo.example"],
    ],
    bids=[
        ["DEMO-05-T1", "REG-D05-01", "Fictional VoltCore Engineering", 4950000, "2025-02-25", True, 88.0, 84.0],
        ["DEMO-05-T1", "REG-D05-02", "Fictional GridShadow Ltd", 5015000, "2025-02-25", False, 80.0, 79.0],
        ["DEMO-05-T1", "REG-D05-03", "Fictional Phantom Electric", 5035000, "2025-02-25", False, 79.0, 78.0],
    ],
    bid_fills=[CLEAN_FILL, WARN_FILL, WARN_FILL],
)
expected.append({"file": "05_Cover_Bidding.xlsx", "expected_risk": "high", "expected_signals": ["cover_bidding"], "notes": "Losing bids clustered +1.3% and +1.7% above winning price."})

# 06 Complementary Bidding
_save_scenario(
    "06_Complementary_Bidding.xlsx",
    tenders=[["DEMO-06-T1", "Fictional School Furniture Procurement", "Ministry of Education", 1500000, "USD", "2025-01-18", "2025-03-05", "education", "Classroom desks and ergonomic chairs.", "ref://DEMO-06-T1", "awarded"]],
    vendors=[
        ["DEMO-06-V1", "Fictional TimberCraft Co", "REG-D06-01", "12 Mill Rd", "2015-03-10", "A. Lee", "a@timber-demo.example"],
        ["DEMO-06-V2", "Fictional EduFurnish Ltd", "REG-D06-02", "14 Mill Rd", "2016-04-11", "B. Tan", "b@edufurnish-demo.example"],
        ["DEMO-06-V3", "Fictional DeskWorks Inc", "REG-D06-03", "16 Mill Rd", "2017-05-12", "C. Lim", "c@deskworks-demo.example"],
    ],
    bids=[
        ["DEMO-06-T1", "REG-D06-01", "Fictional TimberCraft Co", 1480000, "2025-03-01", True, 85.0, 85.0],
        ["DEMO-06-T1", "REG-D06-02", "Fictional EduFurnish Ltd", 1484000, "2025-03-01", False, 84.0, 84.0],
        ["DEMO-06-T1", "REG-D06-03", "Fictional DeskWorks Inc", 1489000, "2025-03-01", False, 83.0, 83.0],
    ],
    bid_fills=[WARN_FILL, WARN_FILL, WARN_FILL],
)
expected.append({"file": "06_Complementary_Bidding.xlsx", "expected_risk": "high", "expected_signals": ["complementary_bidding", "cover_bidding"], "notes": "All 3 bids fall within 0.6% of each other (symmetric complementary pricing)."})

# 07 Vendor Collusion
_save_scenario(
    "07_Vendor_Collusion.xlsx",
    tenders=[["DEMO-07-T1", "Fictional Port Dredging Phase 2", "Maritime Authority", 14000000, "USD", "2025-01-20", "2025-03-10", "infrastructure", "Channel dredging and seawall reinforcement.", "ref://DEMO-07-T1", "awarded"]],
    vendors=[
        ["DEMO-07-V1", "Fictional Trident Marine Ltd", "REG-D07-01", "Suite 400, Harbor Plaza", "2020-02-01", "Victor Vance, Diana Ross", "ops@trident-demo.example"],
        ["DEMO-07-V2", "Fictional Neptune Dredging Co", "REG-D07-02", "Suite 400, Harbor Plaza", "2021-03-15", "Victor Vance", "bids@neptune-demo.example"],
        ["DEMO-07-V3", "Fictional OceanGate Works", "REG-D07-03", "99 Coastal Hwy", "2010-08-01", "Paul Adams", "rfp@oceangate-demo.example"],
    ],
    bids=[
        ["DEMO-07-T1", "REG-D07-01", "Fictional Trident Marine Ltd", 13750000, "2025-03-05", True, 91.0, 88.0],
        ["DEMO-07-T1", "REG-D07-02", "Fictional Neptune Dredging Co", 14200000, "2025-03-05", False, 82.0, 77.0],
        ["DEMO-07-T1", "REG-D07-03", "Fictional OceanGate Works", 15900000, "2025-03-06", False, 79.0, 70.0],
    ],
    rels=[
        ["REG-D07-01", "REG-D07-02", "shared_director", 0.96, "2022-01-10", "2025-03-05"],
        ["REG-D07-01", "REG-D07-02", "shared_address", 0.92, "2022-01-10", "2025-03-05"],
    ],
    bid_fills=[DANGER_FILL, DANGER_FILL, None],
)
expected.append({"file": "07_Vendor_Collusion.xlsx", "expected_risk": "critical", "expected_signals": ["vendor_relation"], "notes": "Winning and competing vendor share director (Victor Vance) and registered address."})

# 08 Mixed Anomalies
_save_scenario(
    "08_Mixed_Anomalies.xlsx",
    tenders=[["DEMO-08-T1", "Fictional National Fiber Backbone", "Ministry of Communications", 25000000, "USD", "2025-01-22", "2025-03-15", "it_services", "Deployment of 800km dark fiber network.", "ref://DEMO-08-T1", "awarded"]],
    vendors=[
        ["DEMO-08-V1", "Fictional Zenith Telecom", "REG-D08-01", "77 Fiber Way", "2019-05-01", "S. Rao, K. Lin", "bids@zenith-demo.example"],
        ["DEMO-08-V2", "Fictional OpticsLink Corp", "REG-D08-02", "77 Fiber Way", "2020-06-01", "S. Rao", "bids@optics-demo.example"],
        ["DEMO-08-V3", "Fictional MetroNet Solutions", "REG-D08-03", "105 City Center", "2011-01-15", "J. Miller", "bids@metronet-demo.example"],
    ],
    bids=[
        ["DEMO-08-T1", "REG-D08-01", "Fictional Zenith Telecom", 11200000, "2025-03-10", True, 85.0, 92.0],
        ["DEMO-08-T1", "REG-D08-02", "Fictional OpticsLink Corp", 11400000, "2025-03-10", False, 81.0, 88.0],
        ["DEMO-08-T1", "REG-D08-03", "Fictional MetroNet Solutions", 26800000, "2025-03-11", False, 86.0, 62.0],
    ],
    rels=[
        ["REG-D08-01", "REG-D08-02", "shared_director", 0.95, "2023-02-01", "2025-03-10"],
        ["REG-D08-01", "REG-D08-02", "shared_bank_account", 0.90, "2023-05-15", "2025-03-10"],
    ],
    bid_fills=[DANGER_FILL, DANGER_FILL, WARN_FILL],
)
expected.append({"file": "08_Mixed_Anomalies.xlsx", "expected_risk": "critical", "expected_signals": ["vendor_relation", "cover_bidding", "price_anomaly"], "notes": "Combines shared director/bank account, +1.8% cover bid, and 55% below-estimate pricing."})

# 09 Invalid Records (quarantine demonstration)
_save_scenario(
    "09_Invalid_Records.xlsx",
    tenders=[
        ["DEMO-09-T1", "", "Ministry of Testing", 500000, "USD", "2025-02-01", "2025-01-01", "other", "Missing title and deadline before published_date.", "ref://DEMO-09-T1", "open"],
        ["DEMO-09-T2", "Fictional Valid Benchmark Tender", "Ministry of Testing", -25000, "USD", "2025-02-01", "not-a-date", "other", "Negative estimated_value and invalid deadline.", "ref://DEMO-09-T2", "open"],
    ],
    vendors=[
        ["DEMO-09-V1", "", "REG-D09-01", "1 Bad St", "2020-01-01", "X", "invalid-email-format"],
    ],
    bids=[
        ["UNRESOLVABLE-TND-999", "UNRESOLVABLE-VEN-999", "NonExistent Vendor", -500, "2025-02-10", False, 50.0, 50.0],
    ],
    bid_fills=[DANGER_FILL],
)
expected.append({"file": "09_Invalid_Records.xlsx", "expected_risk": "quarantined", "expected_signals": ["quarantine_validation"], "notes": "All rows intentionally fail validation (missing title, negative value, bad date, unresolved FK) and should be quarantined."})

# 10 Insufficient Data
_save_scenario(
    "10_Insufficient_Data.xlsx",
    tenders=[["DEMO-10-T1", "Fictional Sole-Source Emergency Supply", "Ministry of Relief", "", "USD", "", "", "supplies", "", "ref://DEMO-10-T1", "open"]],
    vendors=[["DEMO-10-V1", "Fictional Solo Logistics Ltd", "REG-D10-01", "", "", "", ""]],
    bids=[["DEMO-10-T1", "REG-D10-01", "Fictional Solo Logistics Ltd", 450000, "2025-02-10", True, "", ""]],
    bid_fills=[WARN_FILL],
)
expected.append({"file": "10_Insufficient_Data.xlsx", "expected_risk": "insufficient_data", "expected_signals": ["insufficient_data"], "notes": "Single bid and missing estimated_value/dates/description -> triggers insufficient_data status."})

with open(DEMO_DIR / "expected_results.json", "w", encoding="utf-8") as f:
    json.dump({"scenarios": expected}, f, indent=2)


# ── 3. Sample_Tender_Document.pdf ────────────────────────────────────────────

def _build_sample_pdf(path: Path) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=48, rightMargin=48, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#1E3A8A"), spaceAfter=8)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=8)

    story = [
        Paragraph("MINISTRY OF INFRASTRUCTURE AND URBAN DEVELOPMENT", h1),
        Paragraph("<b>INVITATION TO TENDER (SAMPLE DEMONSTRATION DOCUMENT)</b>", body),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4F46E5"), spaceAfter=12),
        Paragraph("Tender Title: Rehabilitation of Northern Corridor Highway Bridge (Phase II)", body),
        Paragraph("Reference Number: MOI/2025/HWY/042", body),
        Paragraph("Department: Ministry of Infrastructure", body),
        Paragraph("Estimated Contract Value: USD 18,500,000", body),
        Paragraph("Published Date: 2025-01-15", body),
        Paragraph("Submission Deadline: 2025-03-01", body),
        Spacer(1, 10),
        Paragraph(
            "Scope of Work: The Ministry of Infrastructure invites sealed technical and financial bids "
            "from qualified civil engineering firms for structural deck strengthening, seismic bearings, "
            "and 14 km approach road resurfacing along the Northern Corridor Highway.",
            body,
        ),
        Spacer(1, 8),
        Paragraph(
            "Pre-qualified prospective bidders include Fictional Cedar Bridges Ltd, Fictional Harbor Civil Inc, "
            "and Fictional Summit Builders. Bidders must submit independent cost schedules and beneficial "
            "ownership declarations prior to the closing deadline.",
            body,
        ),
        Spacer(1, 14),
        Table(
            [
                ["Item", "Description", "Allocation"],
                ["Lot 1", "Bridge Deck & Structural Steel", "USD 11,200,000"],
                ["Lot 2", "Approach Road Resurfacing (14 km)", "USD 7,300,000"],
            ],
            colWidths=[80, 260, 140],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E0E7FF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]),
        ),
    ]
    doc.build(story)


_build_sample_pdf(DEMO_DIR / "Sample_Tender_Document.pdf")

# ── 4. sample_data/README.md ─────────────────────────────────────────────────

readme_text = """# TenderGuard AI — Sample Templates & Demonstration Datasets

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
"""
(OUT_ROOT / "README.md").write_text(readme_text, encoding="utf-8")
print(f"Generated sample_data cleanly in {OUT_ROOT}")
