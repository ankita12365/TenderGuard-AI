"""
Add more variety to investigation cases with detailed notes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.risk_assessment import RiskAssessment
from sqlalchemy import func

def main():
    db = SessionLocal()
    try:
        # Add 2 more UNDER_INVESTIGATION cases
        candidates = db.query(RiskAssessment).filter(
            RiskAssessment.risk_score >= 0.70,
            RiskAssessment.review_status.in_(["FLAGGED_FOR_AUDIT", "pending", None])
        ).order_by(RiskAssessment.risk_score.desc()).limit(2).all()
        
        investigation_scenarios = [
            {
                "assigned_to": "Forensic Analyst Team",
                "priority": "high",
                "notes": "Investigating unusual bid clustering patterns. Three vendors submitted bids within 2% of each other. Checking for shared ownership structures.",
            },
            {
                "assigned_to": "Senior Investigator - Dept B",
                "priority": "medium",
                "notes": "Reviewing vendor background checks. Winner incorporated less than 6 months ago but has significant contract history. Verifying business operations.",
            },
        ]
        
        for i, assessment in enumerate(candidates):
            scenario = investigation_scenarios[i]
            assessment.review_status = "UNDER_INVESTIGATION"
            assessment.priority = scenario["priority"]
            assessment.assigned_to = scenario["assigned_to"]
            assessment.reviewer_notes = scenario["notes"]
            assessment.decision_rationale = "Case opened based on ML risk score and manual flag review. Requires detailed investigation."
            print(f"✓ Tender #{assessment.tender_id} → UNDER_INVESTIGATION ({assessment.assigned_to})")
        
        # Add 2 ESCALATED_TO_ACB cases
        critical = db.query(RiskAssessment).filter(
            RiskAssessment.risk_score >= 0.85,
            RiskAssessment.review_status.in_(["FLAGGED_FOR_AUDIT", "pending", None])
        ).order_by(RiskAssessment.risk_score.desc()).limit(2).all()
        
        for i, assessment in enumerate(critical):
            assessment.review_status = "ESCALATED_TO_ACB"
            assessment.priority = "critical"
            assessment.assigned_to = "Anti-Corruption Bureau - Case Officer"
            assessment.reviewer_notes = f"Multiple red flags detected: (1) Price anomaly >3 standard deviations, (2) Vendor relationship evidence (shared directors), (3) Repeated winner pattern. Escalated per protocol."
            assessment.decision_rationale = "Critical risk indicators warrant ACB investigation. Potential collusion scheme identified."
            print(f"✓ Tender #{assessment.tender_id} → ESCALATED_TO_ACB (Critical)")
        
        # Add 3 more CLEARED with different rationales
        cleared_candidates = db.query(RiskAssessment).filter(
            RiskAssessment.risk_score >= 0.50,
            RiskAssessment.risk_score < 0.70,
            RiskAssessment.review_status.in_(["FLAGGED_FOR_AUDIT", "pending", None])
        ).order_by(RiskAssessment.risk_score.desc()).limit(3).all()
        
        clearance_reasons = [
            {
                "notes": "Initial flag was due to single-bidder scenario. Tender was specialty equipment with limited qualified suppliers. Market research confirms only 2-3 vendors capable nationally. CLEARED.",
                "rationale": "Single-bidder situation justified by technical specifications requiring ISO 9001:2015 certification and 10+ years experience. Pricing verified against comparable tenders in other states.",
            },
            {
                "notes": "Price variance was within acceptable range after correction for regional cost differences. Vendor win rate high but explained by specialization in this department's unique needs. CLEARED.",
                "rationale": "Statistical anomaly resolved after adjusting for department-specific procurement patterns. No collusion evidence found.",
            },
            {
                "notes": "Automated flag triggered by bid submission timing (all within 1-hour window). Investigation revealed this is standard for pre-bid conference attendees. No coordination evidence. CLEARED.",
                "rationale": "Temporal clustering explained by mandatory pre-bid conference schedule. All vendors attended same 2PM briefing, submitted bids same afternoon. Normal procurement behavior.",
            },
        ]
        
        for i, assessment in enumerate(cleared_candidates):
            scenario = clearance_reasons[i]
            assessment.review_status = "CLEARED"
            assessment.priority = "low"
            assessment.assigned_to = "Compliance Officer"
            assessment.reviewer_notes = scenario["notes"]
            assessment.decision_rationale = scenario["rationale"]
            print(f"✓ Tender #{assessment.tender_id} → CLEARED")
        
        db.commit()
        print(f"\n✅ Successfully added variety to investigation cases")
        
        # Print updated summary
        print("\n📊 Updated Status Distribution:")
        statuses = db.query(
            RiskAssessment.review_status,
            func.count(RiskAssessment.id)
        ).group_by(RiskAssessment.review_status).all()
        
        for status, count in statuses:
            status_display = status or "FLAGGED_FOR_AUDIT"
            print(f"   {status_display}: {count}")
        
        print("\n📋 Sample Cases:")
        print("\n🔍 UNDER_INVESTIGATION:")
        under_inv = db.query(RiskAssessment).filter(
            RiskAssessment.review_status == "UNDER_INVESTIGATION"
        ).limit(5).all()
        for a in under_inv:
            print(f"   • Tender #{a.tender_id}: {a.assigned_to} (Priority: {a.priority})")
        
        print("\n🚨 ESCALATED_TO_ACB:")
        escalated = db.query(RiskAssessment).filter(
            RiskAssessment.review_status == "ESCALATED_TO_ACB"
        ).limit(5).all()
        for a in escalated:
            print(f"   • Tender #{a.tender_id}: {a.assigned_to} (Risk: {a.risk_score:.2f})")
        
        print("\n✅ CLEARED:")
        cleared = db.query(RiskAssessment).filter(
            RiskAssessment.review_status == "CLEARED"
        ).limit(5).all()
        for a in cleared:
            print(f"   • Tender #{a.tender_id}: {a.assigned_to}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    main()
