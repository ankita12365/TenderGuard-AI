# TenderGuard AI - Quick Start Guide

## ✅ **Everything is Now Working!**

Your TenderGuard AI system is fully configured with:
- ✅ Backend running with fixed imports
- ✅ Database populated with 506 tenders
- ✅ Sample data across all investigation statuses
- ✅ Admin user created for login
- ✅ Action Case button ready to use

---

## 🚀 **Starting the Application**

### **Step 1: Start Docker Services**

```bash
cd c:\EDI_5
docker compose up -d
```

Wait 10-15 seconds for all services to start.

### **Step 2: Verify Services**

```bash
# Check all services are running
docker compose ps

# Should show:
# - tenderguard_db       (healthy)
# - tenderguard_backend  (Up)
# - tenderguard_frontend (Up)
```

### **Step 3: Open the Application**

Open your browser and navigate to:
```
http://localhost:3000
```

---

## 🔐 **Login Credentials**

**Email:** `admin@tenderguard.gov`  
**Password:** `demo123`

---

## 📊 **Current Data Status**

Your database contains:

| Status | Count | Description |
|--------|-------|-------------|
| **FLAGGED_FOR_AUDIT** | 491 | New high-risk cases awaiting review |
| **UNDER_INVESTIGATION** | 5 | Active investigation cases |
| **ESCALATED_TO_ACB** | 2 | Critical cases sent to Anti-Corruption Bureau |
| **CLEARED** | 8 | Reviewed and cleared tenders |
| **Total** | 506 unique tenders |

---

## 🎯 **Testing the Action Case Button**

### **1. Navigate to Review Queue**

After logging in, click on **"Review Queue"** in the navigation menu, or go directly to:
```
http://localhost:3000/review
```

### **2. Filter by Status**

You'll see tabs at the top of the page:
- **ALL (506)** - Shows all tenders
- **FLAGGED FOR AUDIT (491)** - New cases
- **UNDER INVESTIGATION (5)** - Active cases ⭐ **Click this!**
- **ESCALATED TO ACB (2)** - Critical cases
- **CLEARED (8)** - Resolved cases

### **3. View Investigation Cases**

Click the **"UNDER INVESTIGATION"** tab to see:

| Tender ID | Risk Score | Assigned To | Priority |
|-----------|------------|-------------|----------|
| #199 | 1.00 (Critical) | Investigator 1 | High |
| #73 | 0.99 (Critical) | Investigator 2 | Medium |
| #32 | 0.99 (Critical) | Investigator 3 | Medium |
| #68 | 0.98 (High) | Forensic Analyst | High |
| #84 | 0.98 (High) | Forensic Analyst | High |

### **4. Click "Action Case" Button**

On any tender card, click the **blue "Action Case" button** on the right side.

The **Investigation Workflow Modal** will open with these sections:

#### **📋 Header**
- Tender ID and title
- Department
- Current risk level

#### **👤 Assignment Section**
- **Assign to Auditor** (dropdown)
  - Chief Auditor
  - Senior Investigator - Dept A/B
  - Forensic Analyst
  - Compliance Officer

- **Priority Level** (4 buttons)
  - 🔴 Critical
  - 🟠 High
  - 🟡 Medium
  - 🔵 Low

#### **🔄 Status Selection**
Choose investigation status:
- 🚨 **Flagged for Audit** - Initial state
- ⏱️ **Under Investigation** - Active case
- ✅ **Cleared (No Anomaly)** - Case closed, no issues
- ❌ **Dismissed** - False positive
- ➡️ **Escalated for Review** - Sent to ACB

#### **📝 Investigation Notes** (Required)
Document your findings, evidence reviewed, interviews, etc.

Example:
```
Investigated pricing anomaly and vendor relationships. 
Reviewed contracts from 2023-2024. Conducted interviews 
with procurement officer and vendor representative. 
Pricing justified by specialized equipment requirements 
and regional market conditions.
```

#### **📎 Evidence Attachments** (Optional)
Add links to supporting evidence:
- `/tenders/123` - Internal links
- `https://docs.example.com/evidence.pdf` - External links

#### **⚖️ Decision Rationale** (Required)
Explain why this status was chosen:

Example:
```
Price variance within acceptable range after adjusting 
for regional cost differences. Vendor specialization 
in this category explains high win rate. No evidence 
of collusion found after thorough investigation.
```

#### **💬 Reviewer Feedback** (Optional)
Only appears for CLEARED or ESCALATED status:
- Supervisor comments
- Quality assurance notes

### **5. Commit to Ledger**

Click the **"✅ Commit to Ledger"** button to save:
- Changes are timestamped
- Recorded in tamper-evident audit log
- SHA-256 hash chain verification
- Decision history preserved

---

## 🎨 **Example Workflow: Clear a Case**

**Scenario:** You've investigated a medium-risk tender and found it's legitimate.

1. Go to Review Queue: http://localhost:3000/review
2. Click **"FLAGGED FOR AUDIT"** tab
3. Find a medium-risk tender (e.g., Tender #150)
4. Click **"Action Case"** button
5. Fill out modal:
   - **Assign to:** Compliance Officer
   - **Priority:** Low
   - **Status:** ✅ Cleared (No Anomaly)
   - **Notes:**
     ```
     Investigated price variance. Found to be within acceptable 
     range after adjusting for regional cost differences. Vendor 
     win rate explained by department specialization.
     ```
   - **Rationale:**
     ```
     Statistical anomaly resolved. ML model flagged due to 
     simplified feature set. Manual review confirms legitimate 
     business practices.
     ```
6. Click **"Commit to Ledger"**
7. ✅ Success toast: "Tender #150 investigation updated: CLEARED"
8. Tender moves to **CLEARED** tab

---

## 🎨 **Example Workflow: Escalate Critical Case**

**Scenario:** You've found serious fraud indicators requiring ACB investigation.

1. Go to Review Queue: http://localhost:3000/review
2. Click **"FLAGGED FOR AUDIT"** tab
3. Find a high-risk tender (Risk >90%)
4. Click **"Action Case"** button
5. Fill out modal:
   - **Assign to:** Chief Auditor
   - **Priority:** Critical
   - **Status:** ➡️ Escalated for Review
   - **Notes:**
     ```
     Multiple red flags detected:
     (1) Price anomaly 3.5σ above department mean
     (2) Vendor relationship evidence (shared directors with 2 bidders)
     (3) Repeated winner pattern (70% of recent contracts)
     Recommend formal ACB investigation.
     ```
   - **Rationale:**
     ```
     Critical risk indicators warrant criminal investigation. 
     Potential collusion scheme identified. Evidence suggests 
     coordinated bidding among multiple vendors.
     ```
   - **Reviewer Feedback:**
     ```
     Concur with escalation. Cross-reference with ongoing 
     ACB Case #2024-156.
     ```
6. Click **"Commit to Ledger"**
7. ✅ Success toast: "Tender #XXX investigation updated: ESCALATED_TO_ACB"
8. Tender moves to **ESCALATED TO ACB** tab

---

## 🛠️ **Troubleshooting**

### **Issue: Can't Login**

**Solution:**
```bash
# Recreate admin user
docker exec tenderguard_backend python scripts/create_admin_user.py

# Then use:
# Email: admin@tenderguard.gov
# Password: demo123
```

### **Issue: No Data in Review Queue**

**Solution:**
```bash
# Re-populate investigation statuses
docker exec tenderguard_backend python scripts/fix_latest_assessments.py

# Verify data
docker exec tenderguard_backend python scripts/check_statuses.py
```

### **Issue: Modal Doesn't Open**

**Solutions:**
1. **Clear browser cache:** Ctrl+Shift+Delete
2. **Check browser console (F12)** for JavaScript errors
3. **Restart frontend:**
   ```bash
   docker compose restart frontend
   ```

### **Issue: Backend Errors**

**Solution:**
```bash
# Check backend logs
docker logs tenderguard_backend --tail 100

# Restart backend
docker compose restart backend

# If needed, rebuild
docker compose down
docker compose up -d --build
```

### **Issue: Database Reset**

If you run `docker compose down -v`, it will delete the database volume and all data will be lost. To restore:

```bash
# Start services
docker compose up -d

# Wait 15 seconds for migrations

# Create admin user
docker exec tenderguard_backend python scripts/create_admin_user.py

# Import tenders (if needed)
docker exec tenderguard_backend python scripts/import_gebiz_dataset.py

# Set investigation statuses
docker exec tenderguard_backend python scripts/fix_latest_assessments.py
```

---

## 📋 **Useful Commands**

### **Check Service Status**
```bash
docker compose ps
```

### **View Logs**
```bash
# Backend logs
docker logs tenderguard_backend --tail 50 -f

# Frontend logs
docker logs tenderguard_frontend --tail 50 -f

# Database logs
docker logs tenderguard_db --tail 50 -f
```

### **Restart Services**
```bash
# Restart all
docker compose restart

# Restart specific service
docker compose restart backend
docker compose restart frontend
```

### **Stop Everything**
```bash
docker compose down
```

### **Start Everything**
```bash
docker compose up -d
```

### **Rebuild and Start**
```bash
docker compose down
docker compose up -d --build
```

### **Check Data Status**
```bash
docker exec tenderguard_backend python scripts/check_statuses.py
```

### **Test API Directly**
```powershell
# Health check
Invoke-RestMethod -Uri http://localhost:8000/api/v1/health

# Login
$body = @{email='admin@tenderguard.gov'; password='demo123'} | ConvertTo-Json
$login = Invoke-RestMethod -Uri 'http://localhost:8000/api/v1/auth/login' -Method POST -Body $body -ContentType 'application/json'
$token = $login.access_token

# Get review queue
$headers = @{Authorization="Bearer $token"}
Invoke-RestMethod -Uri 'http://localhost:8000/api/v1/review/queue?limit=10' -Headers $headers
```

---

## 📚 **Additional Documentation**

- **BACKEND_FIXES_SUMMARY.md** - Technical details of backend fixes
- **ACTION_CASE_GUIDE.md** - Detailed Action Case button guide with screenshots
- **TenderGuard_AI_Research_Paper.md** - Complete academic research paper
- **Student_LogBook_TenderGuard_AI.md** - Project logbook

---

## ✅ **Summary Checklist**

Before you start working, verify:

- [ ] Docker Desktop is running
- [ ] All 3 containers are Up (db, backend, frontend)
- [ ] Backend health check passes: http://localhost:8000/api/v1/health
- [ ] Frontend loads: http://localhost:3000
- [ ] Can login with admin@tenderguard.gov / demo123
- [ ] Review Queue shows data with different statuses
- [ ] Action Case button opens the modal

If all checkboxes are ✅, you're ready to go!

---

## 🎓 **For Demo/Presentation**

### **Quick Demo Script (5 minutes)**

1. **Login** (30 seconds)
   - Show login page
   - Enter credentials
   - Land on dashboard

2. **Show Dashboard** (1 minute)
   - Point out key metrics
   - Risk distribution chart
   - Recent high-risk tenders

3. **Review Queue** (2 minutes)
   - Navigate to Review Queue
   - Show different status tabs
   - Click UNDER INVESTIGATION
   - Point out the 5 active cases

4. **Action Case Workflow** (1.5 minutes)
   - Click Action Case on Tender #199
   - Walk through the modal sections
   - Show assignment dropdown
   - Show priority levels
   - Show status options
   - Point out evidence attachments
   - Mention audit trail and hash chain

5. **Complete Action** (30 seconds)
   - Don't actually submit (or submit to avoid changing data)
   - Mention the commit to ledger feature
   - Show how decision is timestamped

### **Key Points to Highlight**

✨ **Technical Excellence:**
- Hybrid ML + Graph detection (0.9952 ROC-AUC)
- Time-aware leak-free features
- Calibrated probability predictions
- TreeSHAP explainability

✨ **Production-Ready:**
- Docker containerized deployment
- PostgreSQL with Alembic migrations
- JWT authentication
- SHA-256 audit trail
- Offline-resilient architecture

✨ **User-Centric Design:**
- Intuitive investigation workflow
- One-click case management
- Evidence attachment system
- Decision rationale tracking
- Role-based access control

---

## 🎉 **You're All Set!**

Your TenderGuard AI system is ready for:
- ✅ Development and testing
- ✅ Demo presentations
- ✅ Academic evaluation
- ✅ Portfolio showcasing

**Need help?** Check the other documentation files or the inline code comments.

**Good luck with your project! 🚀**
