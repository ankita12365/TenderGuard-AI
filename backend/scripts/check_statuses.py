import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.risk_assessment import RiskAssessment
from sqlalchemy import func

db = SessionLocal()
statuses = db.query(RiskAssessment.review_status, func.count(RiskAssessment.id)).group_by(RiskAssessment.review_status).all()

print("Current statuses:")
for s, c in statuses:
    print(f"  {s or 'FLAGGED_FOR_AUDIT'}: {c}")

# Show some high-risk ones that could be changed
high_risk = db.query(RiskAssessment).filter(
    RiskAssessment.risk_score >= 0.80
).order_by(RiskAssessment.risk_score.desc()).limit(10).all()

print(f"\n10 highest risk tenders:")
for a in high_risk:
    print(f"  Tender #{a.tender_id}: Risk={a.risk_score:.2f}, Status={a.review_status or 'FLAGGED_FOR_AUDIT'}")

db.close()
