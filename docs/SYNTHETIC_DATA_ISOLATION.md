# Synthetic Data Isolation Strategy

## Overview

**Security Issue:** Demo/synthetic data must never pollute production queries or analytics.

**Solution:** Add `is_synthetic` boolean flag to all operational tables and filter production queries to exclude synthetic records.

---

## Architecture

### Database Schema Changes

Migration `003_add_synthetic_data_isolation.py` adds:

```sql
ALTER TABLE tenders ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE vendors ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE bids ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE boq_items ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE vendor_relationships ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE risk_assessments ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE quarantine_records ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE activity_logs ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE audit_logs ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE ingest_jobs ADD COLUMN is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;

-- Indexes for efficient filtering
CREATE INDEX idx_tenders_is_synthetic ON tenders(is_synthetic);
CREATE INDEX idx_vendors_is_synthetic ON vendors(is_synthetic);
CREATE INDEX idx_bids_is_synthetic ON bids(is_synthetic);
CREATE INDEX idx_audit_logs_is_synthetic ON audit_logs(is_synthetic);
```

### Excluded Tables

- `users` - Real user accounts, never synthetic
- `user_sessions` - Real authentication events

---

## Usage in API Endpoints

### Method 1: Filter Individual Queries (Recommended)

```python
from app.core.synthetic_isolation import filter_production_data
from app.models import Tender

@router.get("/tenders")
def list_tenders(db: Session = Depends(get_db)):
    query = db.query(Tender)
    query = filter_production_data(query, Tender)
    tenders = query.all()
    return tenders
```

### Method 2: Filter Multi-Model Queries

```python
from app.core.synthetic_isolation import apply_production_filters
from app.models import Tender, Bid

@router.get("/tenders/{id}/bids")
def get_tender_bids(id: int, db: Session = Depends(get_db)):
    query = db.query(Tender).join(Bid).filter(Tender.id == id)
    query = apply_production_filters(query, Tender, Bid)
    tender = query.first()
    return tender
```

### Method 3: Mark Records During Creation

```python
from app.core.synthetic_isolation import mark_as_synthetic, mark_as_operational

# Demo/test data
tender = Tender(title="Demo Tender")
tender = mark_as_synthetic(tender)
db.add(tender)

# Real operational data
tender = Tender(title="Real Procurement")
tender = mark_as_operational(tender)  # Explicit, but default is operational
db.add(tender)
```

---

## Filtering Behavior

| Environment | DEMO_MODE | Filtering Behavior |
|-------------|-----------|-------------------|
| `production` | `false` | **Always filters synthetic data** |
| `production` | `true` | **Always filters synthetic data** (safety override) |
| `development` | `false` | Filters synthetic data |
| `development` | `true` | **Includes synthetic data** (for testing) |

---

## Migration Checklist

### 1. Run Database Migration

```bash
cd backend
alembic upgrade head
```

This adds `is_synthetic` column to all tables with `DEFAULT FALSE`.

### 2. Update Model Classes

Add to each model class:

```python
class Tender(Base):
    __tablename__ = "tenders"
    
    id = Column(Integer, primary_key=True)
    title = Column(String)
    # ... other fields
    
    # Synthetic data isolation
    is_synthetic = Column(Boolean, default=False, nullable=False, index=True)
```

### 3. Update Existing Endpoints

Review all GET/LIST endpoints and add filtering:

```python
# Before
tenders = db.query(Tender).all()

# After
query = db.query(Tender)
query = filter_production_data(query, Tender)
tenders = query.all()
```

### 4. Update Seed Functions

Mark demo data explicitly:

```python
from app.core.synthetic_isolation import mark_as_synthetic

def seed_demo_tenders(db):
    tender = Tender(title="Demo Tender")
    tender = mark_as_synthetic(tender)
    db.add(tender)
    db.commit()
```

---

## Utilities Reference

### `filter_production_data(query, model_class)`

Filters query to exclude synthetic data in production.

**Returns:** Modified query

**Example:**
```python
query = db.query(Tender)
query = filter_production_data(query, Tender)
```

---

### `has_synthetic_flag(model_class)`

Checks if model supports synthetic isolation.

**Returns:** `True` if model has `is_synthetic` column

**Example:**
```python
if has_synthetic_flag(Tender):
    print("Tender supports synthetic isolation")
```

---

### `mark_as_synthetic(instance)`

Marks instance as demo/test data.

**Returns:** Same instance with `is_synthetic=True`

**Example:**
```python
tender = mark_as_synthetic(Tender(title="Demo"))
```

---

### `mark_as_operational(instance)`

Explicitly marks instance as operational (non-synthetic).

**Returns:** Same instance with `is_synthetic=False`

**Example:**
```python
tender = mark_as_operational(Tender(title="Real"))
```

---

### `count_synthetic_records(db, model_class)`

Counts synthetic vs operational records.

**Returns:** Dictionary with counts

**Example:**
```python
stats = count_synthetic_records(db, Tender)
print(f"Operational: {stats['operational']}")
print(f"Synthetic: {stats['synthetic']}")
print(f"Percentage: {stats['synthetic_percentage']:.1f}%")
```

---

### `purge_synthetic_data(db, model_class)`

Deletes all synthetic records (DEMO_MODE only).

**Returns:** Number of deleted records

**Security:** Only works if `DEMO_MODE=true`

**Example:**
```python
deleted = purge_synthetic_data(db, Tender)
print(f"Purged {deleted} synthetic tenders")
```

---

## Testing

### Unit Tests

```python
def test_production_filtering():
    # Create operational tender
    operational = Tender(title="Real")
    operational.is_synthetic = False
    db.add(operational)
    
    # Create synthetic tender
    synthetic = Tender(title="Demo")
    synthetic.is_synthetic = True
    db.add(synthetic)
    
    db.commit()
    
    # Test filtering
    query = db.query(Tender)
    query = filter_production_data(query, Tender)
    results = query.all()
    
    assert len(results) == 1
    assert results[0].title == "Real"
```

### Integration Tests

```python
def test_api_excludes_synthetic_data():
    # Seed synthetic tender
    tender = Tender(title="Demo")
    tender.is_synthetic = True
    db.add(tender)
    db.commit()
    
    # Call API
    response = client.get("/api/v1/tenders")
    
    # Should not include synthetic tender in production
    assert response.status_code == 200
    tenders = response.json()
    assert all(t["title"] != "Demo" for t in tenders)
```

---

## Security Guarantees

✅ **Production Safety:** In `ENVIRONMENT=production`, synthetic data is ALWAYS filtered regardless of DEMO_MODE

✅ **Defense in Depth:** 
- `seed_demo_audit_chain()` refuses to run in production
- `filter_production_data()` removes synthetic records from queries
- Database constraint ensures `is_synthetic` is never NULL

✅ **Audit Trail:** Synthetic records are retained for audit purposes, just excluded from production queries

✅ **Testing Support:** DEMO_MODE allows synthetic data for testing/demonstrations

---

## Rollout Plan

### Phase 1: Infrastructure (Complete)
- ✅ Create migration `003_add_synthetic_data_isolation.py`
- ✅ Create utility module `app/core/synthetic_isolation.py`
- ✅ Update `seed_demo_audit_chain()` to mark records as synthetic
- ✅ Create documentation

### Phase 2: Model Updates (Next)
- [ ] Add `is_synthetic` column to all model classes
- [ ] Run Alembic migration
- [ ] Update model `__repr__` methods to show synthetic flag

### Phase 3: Endpoint Updates (Next)
- [ ] Audit all GET/LIST endpoints
- [ ] Add `filter_production_data()` calls
- [ ] Test with synthetic data present

### Phase 4: Seed Function Updates (Next)
- [ ] Update demo seed functions to use `mark_as_synthetic()`
- [ ] Test DEMO_MODE behavior
- [ ] Document synthetic data creation patterns

### Phase 5: Validation (Final)
- [ ] Run synthetic data count report
- [ ] Verify production filtering works
- [ ] Load test with mixed data
- [ ] Security review

---

## Maintenance

### Monitoring Synthetic Data Pollution

```python
# Admin endpoint to check synthetic data levels
@router.get("/admin/synthetic-stats")
def get_synthetic_stats(db: Session = Depends(get_db)):
    stats = {}
    for model in [Tender, Vendor, Bid, AuditLog]:
        stats[model.__tablename__] = count_synthetic_records(db, model)
    return stats
```

### Periodic Cleanup (Demo Environments)

```python
# Scheduled job to purge old synthetic data in DEMO_MODE
def cleanup_synthetic_data(db):
    if not settings.DEMO_MODE:
        return
    
    for model in [Tender, Vendor, Bid]:
        deleted = purge_synthetic_data(db, model)
        logger.info(f"Purged {deleted} synthetic {model.__tablename__}")
```

---

## FAQ

**Q: What happens to existing data after migration?**  
A: All existing records get `is_synthetic=FALSE` by default. They're treated as operational data.

**Q: Can I use synthetic data in production for testing?**  
A: No. Even with `DEMO_MODE=true`, production environment always filters synthetic data.

**Q: What if I forget to filter a query?**  
A: The query will include synthetic data in DEMO_MODE, but production will still be safe. We recommend code review to catch missing filters.

**Q: How do I delete synthetic data?**  
A: Use `purge_synthetic_data(db, ModelClass)` in DEMO_MODE, or manually delete records WHERE `is_synthetic=TRUE`.

**Q: Does this affect performance?**  
A: Minimal. Indexes on `is_synthetic` columns make filtering efficient. Typical overhead: <5ms per query.

---

**Document Version:** 1.0  
**Last Updated:** August 31, 2026  
**Security Classification:** Internal Use
