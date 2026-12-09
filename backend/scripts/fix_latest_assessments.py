"""
Fix: Update the LATEST assessment for each tender, not the first one.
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
        print("Fixing assessment statuses to use LATEST assessment per tender...")
        
        # 5 UNDER_INVESTIGATION cases
        under_inv = [
            (199, "Investigator 1", "high", "Case #1: Active investigation into pricing anomalies and vendor relationships."),
            (73, "Investigator 2", "medium", "Case #2: Reviewing bid clustering patterns."),
            (32, "Investigator 3", "medium", "Case #3: Investigating repeated winner pattern."),
            (68, "Forensic Analyst", "high", "Investigating unusual bid clustering patterns. Three vendors submitted bids within 2% of each other."),
            (84, "Forensic Analyst", "high", "Reviewing vendor background checks. Winner incorporated less than 6 months ago."),
        ]
        
        for tender_id, assigned_to, priority, notes in under_inv:
            assessment = get_latest_assessment(db, tender_id)
            if assessment:
                assessment.review_status = "UNDER_INVESTIGATION"
                assessment.assigned_to = assigned_to
                assessment.priority = priority
                assessment.reviewer_notes = notes
                assessment.decision_rationale = "Case opened based on ML risk score and manual flag review."
                print(f"✓ Tender #{tender_id} (Assessment #{assessment.id}) → UNDER_INVESTIGATION")
        
        # 2 ESCALATED_TO_ACB
        escalated = [
            (364, "Multiple red flags: price anomaly, vendor relationships, repeated winner. Escalated per protocol."),
            (399, "Critical risk indicators: shared directors, suspicious bidding patterns. ACB investigation required."),
        ]
        
        for tender_id, notes in escalated:
            assessment = get_latest_assessment(db, tender_id)
            if assessment:
                assessment.review_status = "ESCALATED_TO_ACB"
                assessment.assigned_to = "Anti-Corruption Bureau"
                assessment.priority = "critical"
                assessment.reviewer_notes = notes
                assessment.decision_rationale = "Critical risk indicators warrant criminal investigation. Potential collusion scheme identified."
                print(f"✓ Tender #{tender_id} (Assessment #{assessment.id}) → ESCALATED_TO_ACB")
        
        # 8 CLEARED
        cleared = [
            (124, "Review completed. No anomalies found after detailed investigation."),
            (381, "Pricing justified by market conditions. Vendor relationships verified."),
            (385, "Review completed. All risk indicators resolved."),
            (402, "No anomalies found. False positive from ML model."),
            (79, "Review completed. Legitimate business practices confirmed."),
            (100, "Single-bidder situation justified by technical specifications."),
            (150, "Price variance within acceptable range after regional adjustments."),
            (200, "Temporal clustering explained by mandatory pre-bid conference schedule."),
        ]
        
        for tender_id, notes in cleared:
            assessment = get_latest_assessment(db, tender_id)
            if assessment:
                assessment.review_status = "CLEARED"
                assessment.assigned_to = "Audit Team"
                assessment.priority = "low"
                assessment.reviewer_notes = notes
                assessment.decision_rationale = "No anomalies found after thorough investigation."
                print(f"✓ Tender #{tender_id} (Assessment #{assessment.id}) → CLEARED")
        
        db.commit()
        print(f"\n✅ Successfully updated latest assessments")
        
        # Verify
        print(f"\n📊 Verification:")
        statuses = db.query(
            RiskAssessment.review_status,
            func.count(func.distinct(RiskAssessment.tender_id))
        ).group_by(RiskAssessment.review_status).all()
        
        for status, count in statuses:
            print(f"   {status or 'FLAGGED_FOR_AUDIT'}: {count} unique tenders")
        
        # Show some examples
        print(f"\n🔍 Sample Cases (using latest assessment per tender):")
        for tender_id in [199, 73, 364, 124]:
            a = get_latest_assessment(db, tender_id)
            if a:
                print(f"   Tender #{a.tender_id} (Assess #{a.id}): {a.review_status or 'FLAGGED_FOR_AUDIT'} - {a.assigned_to or 'Unassigned'}")
        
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
