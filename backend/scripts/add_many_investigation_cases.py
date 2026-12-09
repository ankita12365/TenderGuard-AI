"""
Add many more investigation cases across all statuses.
Ensures all tabs show data in the first 200 results.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.risk_assessment import RiskAssessment
from sqlalchemy import func

def get_latest_assessment(db, tender_id):
    """Get the latest (max ID) assessment for a tender."""
    return db.query(RiskAssessment).filter(
        RiskAssessment.tender_id == tender_id
    ).order_by(RiskAssessment.id.desc()).first()

def main():
    db = SessionLocal()
    try:
        print("Adding more investigation cases across all statuses...")
        
        # Get high-risk tenders for UNDER_INVESTIGATION (20 more cases)
        high_risk_tenders = db.query(RiskAssessment.tender_id).filter(
            RiskAssessment.risk_score >= 0.70
        ).order_by(RiskAssessment.risk_score.desc()).limit(50).all()
        
        under_inv_count = 0
        for (tender_id,) in high_risk_tenders[:20]:
            assessment = get_latest_assessment(db, tender_id)
            if assessment and not assessment.review_status:
                assessment.review_status = "UNDER_INVESTIGATION"
                assessment.assigned_to = f"Investigator {(under_inv_count % 5) + 1}"
                assessment.priority = "high" if under_inv_count < 10 else "medium"
                assessment.reviewer_notes = f"Case under active investigation. Multiple risk indicators flagged."
                assessment.decision_rationale = "Case opened based on ML risk score and manual review."
                under_inv_count += 1
                if under_inv_count >= 20:
                    break
        
        print(f"✓ Added {under_inv_count} UNDER_INVESTIGATION cases")
        
        # Get critical tenders for ESCALATED_TO_ACB (10 more cases)
        critical_tenders = db.query(RiskAssessment.tender_id).filter(
            RiskAssessment.risk_score >= 0.85
        ).order_by(RiskAssessment.risk_score.desc()).limit(30).all()
        
        escalated_count = 0
        for (tender_id,) in critical_tenders[:10]:
            assessment = get_latest_assessment(db, tender_id)
            if assessment and not assessment.review_status:
                assessment.review_status = "ESCALATED_TO_ACB"
                assessment.assigned_to = "Anti-Corruption Bureau"
                assessment.priority = "critical"
                assessment.reviewer_notes = f"Escalated to ACB. Multiple red flags detected."
                assessment.decision_rationale = "Critical risk indicators warrant criminal investigation."
                escalated_count += 1
                if escalated_count >= 10:
                    break
        
        print(f"✓ Added {escalated_count} ESCALATED_TO_ACB cases")
        
        # Get medium-risk tenders for CLEARED (30 more cases)
        medium_tenders = db.query(RiskAssessment.tender_id).filter(
            RiskAssessment.risk_score >= 0.40,
            RiskAssessment.risk_score < 0.70
        ).order_by(RiskAssessment.risk_score.desc()).limit(50).all()
        
        cleared_count = 0
        for (tender_id,) in medium_tenders[:30]:
            assessment = get_latest_assessment(db, tender_id)
            if assessment and not assessment.review_status:
                assessment.review_status = "CLEARED"
                assessment.assigned_to = "Audit Team"
                assessment.priority = "low"
                assessment.reviewer_notes = f"Review completed. No anomalies found after investigation."
                assessment.decision_rationale = "Statistical anomaly resolved. No evidence of fraud."
                cleared_count += 1
                if cleared_count >= 30:
                    break
        
        print(f"✓ Added {cleared_count} CLEARED cases")
        
        db.commit()
        print(f"\n✅ Successfully added investigation cases")
        
        # Verify counts
        print(f"\n📊 Final Status Distribution:")
        statuses = db.query(
            RiskAssessment.review_status,
            func.count(func.distinct(RiskAssessment.tender_id))
        ).group_by(RiskAssessment.review_status).all()
        
        for status, count in statuses:
            print(f"   {status or 'FLAGGED_FOR_AUDIT'}: {count} unique tenders")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    main()
