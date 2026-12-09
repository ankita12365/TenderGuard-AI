import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.risk_assessment import RiskAssessment

db = SessionLocal()

# Set 2 more to UNDER_INVESTIGATION
under_inv_ids = [68, 84]
for tid in under_inv_ids:
    a = db.query(RiskAssessment).filter(RiskAssessment.tender_id == tid).first()
    if a:
        a.review_status = "UNDER_INVESTIGATION"
        a.priority = "high"
        a.assigned_to = "Forensic Analyst"
        a.reviewer_notes = f"Case under active investigation. Multiple risk indicators flagged."
        print(f"✓ Tender #{tid} → UNDER_INVESTIGATION")

# Set 2 to ESCALATED_TO_ACB
escalated_ids = [364, 399]
for tid in escalated_ids:
    a = db.query(RiskAssessment).filter(RiskAssessment.tender_id == tid).first()
    if a:
        a.review_status = "ESCALATED_TO_ACB"
        a.priority = "critical"
        a.assigned_to = "Anti-Corruption Bureau"
        a.reviewer_notes = f"Escalated to ACB for formal investigation. Critical risk factors detected."
        a.decision_rationale = "Multiple collusion indicators warrant criminal investigation."
        print(f"✓ Tender #{tid} → ESCALATED_TO_ACB")

# Set 3 more to CLEARED
cleared_ids = [100, 150, 200]
for tid in cleared_ids:
    a = db.query(RiskAssessment).filter(RiskAssessment.tender_id == tid).first()
    if a:
        a.review_status = "CLEARED"
        a.priority = "low"
        a.assigned_to = "Audit Team"
        a.reviewer_notes = f"Review completed. All risk indicators resolved."
        a.decision_rationale = "No anomalies found after thorough investigation."
        print(f"✓ Tender #{tid} → CLEARED")

db.commit()
print("\n✅ Statuses updated successfully!")
db.close()
