"""
Update some tender review statuses for demonstration.
Sets various tenders to UNDER_INVESTIGATION and CLEARED status.
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.risk_assessment import RiskAssessment
from sqlalchemy import func

def main():
    db = SessionLocal()
    try:
        # Get all assessments
        assessments = db.query(RiskAssessment).all()
        print(f"Found {len(assessments)} total assessments")
        
        # Get high-risk assessments
        high_risk = db.query(RiskAssessment).filter(
            RiskAssessment.risk_score >= 0.70
        ).order_by(RiskAssessment.risk_score.desc()).limit(10).all()
        
        if len(high_risk) >= 3:
            # Set 3 to UNDER_INVESTIGATION
            for i, assessment in enumerate(high_risk[:3]):
                assessment.review_status = "UNDER_INVESTIGATION"
                assessment.priority = "high" if i == 0 else "medium"
                assessment.assigned_to = f"Investigator {i+1}"
                assessment.reviewer_notes = f"Case #{i+1}: Active investigation into pricing anomalies and vendor relationships."
                print(f"✓ Tender #{assessment.tender_id} → UNDER_INVESTIGATION (Risk: {assessment.risk_score:.2f})")
        
        # Get medium-risk assessments
        medium_risk = db.query(RiskAssessment).filter(
            RiskAssessment.risk_score >= 0.40,
            RiskAssessment.risk_score < 0.70
        ).order_by(RiskAssessment.risk_score.desc()).limit(10).all()
        
        if len(medium_risk) >= 5:
            # Set 5 to CLEARED
            for i, assessment in enumerate(medium_risk[:5]):
                assessment.review_status = "CLEARED"
                assessment.priority = "low"
                assessment.assigned_to = "Audit Team"
                assessment.reviewer_notes = f"Review completed. No anomalies found after detailed investigation."
                assessment.decision_rationale = "Pricing justified by market conditions. Vendor relationships verified as legitimate business partnerships."
                print(f"✓ Tender #{assessment.tender_id} → CLEARED (Risk: {assessment.risk_score:.2f})")
        
        # Set some to ESCALATED_TO_ACB
        escalated = db.query(RiskAssessment).filter(
            RiskAssessment.risk_score >= 0.85
        ).order_by(RiskAssessment.risk_score.desc()).limit(2).all()
        
        for i, assessment in enumerate(escalated):
            if assessment.review_status != "UNDER_INVESTIGATION":  # Don't overwrite the ones we just set
                assessment.review_status = "ESCALATED_TO_ACB"
                assessment.priority = "critical"
                assessment.assigned_to = "Anti-Corruption Bureau"
                assessment.reviewer_notes = f"Critical case escalated to ACB. Multiple red flags detected."
                assessment.decision_rationale = "Evidence of potential collusion. Shared directors and suspicious bidding patterns."
                print(f"✓ Tender #{assessment.tender_id} → ESCALATED_TO_ACB (Risk: {assessment.risk_score:.2f})")
        
        db.commit()
        print(f"\n✅ Successfully updated tender statuses")
        
        # Print summary
        print("\n📊 Status Distribution:")
        statuses = db.query(
            RiskAssessment.review_status,
            func.count(RiskAssessment.id)
        ).group_by(RiskAssessment.review_status).all()
        
        for status, count in statuses:
            status_display = status or "FLAGGED_FOR_AUDIT"
            print(f"   {status_display}: {count}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    main()
