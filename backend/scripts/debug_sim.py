from app.services.simulator import run_simulation, _evaluate_simulated_signals
from app.services.trained_model import model_service

print("Model loaded:", model_service.is_loaded)

# Test _evaluate_simulated_signals directly
subs = _evaluate_simulated_signals("bid_rotation", 0, 8, [], 0.15)
print("Sub-scores t0:", subs)
score = model_service.predict_composite_score(subs)
print("Composite from t0:", score)

subs2 = _evaluate_simulated_signals("bid_rotation", 7, 8, [], 0.15)
print("Sub-scores t7:", subs2)
score2 = model_service.predict_composite_score(subs2)
print("Composite from t7:", score2)

# Full simulation
r = run_simulation("bid_rotation", 4, 8, 0.15, "Public Works")
print("\nSensitivity:", r["sensitivity_pct"])
for t in r["tenders"]:
    print(f"  #{t['tender_id']} composite={t['composite_score']:.1f} status={t['status']}")
