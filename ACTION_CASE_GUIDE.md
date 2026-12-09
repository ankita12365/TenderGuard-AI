# TenderGuard AI - Action Case Button Guide

## ✅ **Backend is Working!**

Your backend is now fully operational with sample investigation cases across all statuses.

## 📊 **Current Data Distribution**

```
Total Tenders: 1,008
├── FLAGGED FOR AUDIT:     993 tenders
├── UNDER INVESTIGATION:   5 tenders  
├── ESCALATED TO ACB:      2 tenders
└── CLEARED:               8 tenders
```

## 🎯 **How to Use the Action Case Button**

### Step 1: Navigate to Review Queue
```
http://localhost:3000/review
```

### Step 2: Filter by Status
Click on the status tabs at the top:

#### **UNDER INVESTIGATION (5 cases)**
- **Tender #199**: Risk 1.00 (Critical)
  - Assigned to: Investigator 1
  - Priority: High
  
- **Tender #73**: Risk 0.99 (Critical)
  - Assigned to: Investigator 2
  - Priority: Medium
  
- **Tender #32**: Risk 0.99 (Critical)
  - Assigned to: Investigator 3
  - Priority: Medium

- **Tender #68**: Risk 0.98 (High)
  - Assigned to: Forensic Analyst
  - Priority: High

- **Tender #84**: Risk 0.98 (High)
  - Assigned to: Forensic Analyst
  - Priority: High

#### **ESCALATED TO ACB (2 cases)**
- **Tender #364**: Risk 0.98 (Critical)
  - Assigned to: Anti-Corruption Bureau
  - Priority: Critical
  - Notes: "Escalated to ACB for formal investigation"

- **Tender #399**: Risk 0.98 (Critical)
  - Assigned to: Anti-Corruption Bureau
  - Priority: Critical

#### **CLEARED (8 cases)**
- Tenders: #124, #381, #385, #402, #79, #100, #150, #200
- All reviewed and cleared by Audit Team
- Rationale: "No anomalies found after thorough investigation"

### Step 3: Click "Action Case" Button

For any tender in the list, click the **blue "Action Case" button** on the right side.

### Step 4: Fill Out Investigation Workflow Modal

The modal will open with these fields:

#### **1. Assign to Auditor**
Dropdown options:
- Chief Auditor
- Senior Investigator - Dept A
- Senior Investigator - Dept B
- Forensic Analyst
- Compliance Officer

#### **2. Priority Level**
Four buttons (Critical / High / Medium / Low):
- **Critical**: Red - Urgent action required
- **High**: Orange - High priority
- **Medium**: Amber - Standard priority
- **Low**: Blue - Low priority

#### **3. Investigation Status**
Choose from:
- 🚨 **Flagged for Audit** - Initial state
- ⏱️ **Under Investigation** - Active case
- ✅ **Cleared (No Anomaly)** - Case closed, no issues
- ❌ **Dismissed** - False positive
- ➡️ **Escalated for Review** - Sent to ACB

#### **4. Investigation Notes** (Required)
Textarea for documenting:
- Investigation findings
- Evidence reviewed
- Interviews conducted
- Data analysis results

Example:
```
Investigated pricing anomaly. Reviewed vendor background checks. 
Conducted interviews with procurement officer and vendor representative.
Pricing justified by specialized equipment requirements.
```

#### **5. Evidence Attachments** (Optional)
Add links to evidence:
- Document URLs
- Internal tender links (/tenders/123)
- External reports

#### **6. Decision Rationale** (Required)
Explain why this status was chosen:
- Statistical justification
- Risk assessment summary
- Legal/compliance reasoning

Example:
```
Price variance within acceptable range after adjusting for 
regional cost differences. Vendor specialization explains 
win rate. No collusion evidence found.
```

#### **7. Reviewer Feedback** (Optional)
Only shown for CLEARED or ESCALATED status:
- Supervisor comments
- Quality assurance notes

### Step 5: Commit to Ledger

Click the **"Commit to Ledger"** button to save:
- Changes are timestamped
- Recorded in tamper-evident audit log (SHA-256 hash chain)
- Decision history preserved
- Cannot be altered without detection

## 🔧 **Troubleshooting**

### Modal Doesn't Open?

1. **Check Browser Console** (Press F12):
   ```javascript
   // Look for errors like:
   // - React component errors
   // - Network errors
   // - State management issues
   ```

2. **Clear Browser Cache**:
   - Chrome/Edge: `Ctrl + Shift + Delete`
   - Select "Cached images and files"
   - Reload page

3. **Verify Data Loading**:
   - Open Network tab (F12)
   - Reload page
   - Check for `/api/v1/review/queue` request
   - Should return 200 OK with JSON data

4. **Test API Directly**:
   ```bash
   # PowerShell
   Invoke-RestMethod -Uri http://localhost:8000/api/v1/review/queue
   ```

5. **Check Docker Logs**:
   ```bash
   docker logs tenderguard_backend --tail 50
   docker logs tenderguard_frontend --tail 50
   ```

### Button Clicks But Nothing Happens?

1. **Check React DevTools**:
   - Install React Developer Tools extension
   - Open Components tab
   - Find `ReviewQueue` component
   - Check `selectedItem` state (should update on click)

2. **Look for Z-Index Issues**:
   - Modal has `z-50` class (should be highest)
   - Inspect element to verify modal is rendered
   - Check if modal is behind other elements

3. **Verify State Management**:
   ```javascript
   // Modal only renders when selectedItem is set:
   {selectedItem && <InvestigationWorkflowModal ... />}
   ```

4. **Test with Different Tender**:
   - Try clicking different tenders
   - Check if specific tender has data issues

### Data Not Showing?

1. **Re-run Status Script**:
   ```bash
   docker exec tenderguard_backend python scripts/set_more_statuses.py
   ```

2. **Check Database**:
   ```bash
   docker exec tenderguard_backend python scripts/check_statuses.py
   ```

3. **Restart Services**:
   ```bash
   docker compose restart backend frontend
   ```

## 🎨 **What You Should See**

### Review Queue Page:
```
┌─────────────────────────────────────────────────────────────┐
│ 📋 PROCUREMENT CASE MANAGEMENT & INVESTIGATIVE WORKFLOW      │
│    Active Review Queue & Decision Tracking                   │
├─────────────────────────────────────────────────────────────┤
│ [ALL 1008] [FLAGGED FOR AUDIT 993] [UNDER INVESTIGATION 5]  │
│ [ESCALATED TO ACB 2] [CLEARED 8]                             │
├─────────────────────────────────────────────────────────────┤
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ NATIONAL WATER AUTHORITY   [FLAGGED FOR AUDIT]          │ │
│ │ Mesh B2B Markets — New Lori 2023          🔴 High       │ │
│ │                                                           │ │
│ │ [🤖 Ask Assistant]  [Action Case]  [🔗]                  │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### Investigation Workflow Modal:
```
┌───────────────────────────────────────────────────────────────┐
│ Investigation Workflow — Tender #199                      [X] │
│ Mesh B2B Markets — New Lori 2023                             │
│ Department: NATIONAL WATER AUTHORITY | Current Risk: HIGH     │
├───────────────────────────────────────────────────────────────┤
│                                                                │
│ 👤 Assign to Auditor          ⚠️ Priority Level               │
│ [Chief Auditor ▼]             [Critical][High][Med][Low]      │
│                                                                │
│ Investigation Status                                           │
│ ┌─────────────────┐ ┌─────────────────────────────────────┐  │
│ │ 🚨 Flagged       │ │ ⏱️ Under Investigation              │  │
│ └─────────────────┘ └─────────────────────────────────────┘  │
│ ┌─────────────────────────────────┐ ┌───────────────────────┐│
│ │ ✅ Cleared                       │ │ ➡️ Escalated          ││
│ └─────────────────────────────────┘ └───────────────────────┘│
│                                                                │
│ Investigation Notes *                                          │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Document investigation findings...                        │ │
│ │                                                           │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                                │
│ 📎 Evidence Attachments & Links                                │
│ [https://evidence-link.com/doc.pdf                      ] Add │
│                                                                │
│ Decision Rationale *                                           │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Explain why this status was chosen...                    │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                                │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Decision will be timestamped and recorded in ledger       │ │
│ │                      [Cancel] [✅ Commit to Ledger]       │ │
│ └──────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────┘
```

## 📝 **Example Workflow**

### Scenario: Clear a False Positive

1. Click **"FLAGGED FOR AUDIT"** tab
2. Find a medium-risk tender (50-70% risk score)
3. Click **"Action Case"** button
4. Modal opens - Fill out:
   - Assign to: **Compliance Officer**
   - Priority: **Low**
   - Status: **✅ Cleared (No Anomaly)**
   - Notes: 
     ```
     Investigated price variance. Found to be within acceptable range 
     after adjusting for regional cost differences. Vendor win rate 
     explained by department specialization. No evidence of collusion.
     ```
   - Rationale:
     ```
     Statistical anomaly resolved. ML model flagged due to simplified 
     feature set. Manual review confirms legitimate business practices.
     ```
5. Click **"Commit to Ledger"**
6. Toast notification: ✅ "Tender #XXX investigation updated: CLEARED"
7. Tender moves to **CLEARED** tab

### Scenario: Escalate Critical Case

1. Click **"FLAGGED FOR AUDIT"** tab
2. Find a high-risk tender (>90% risk score)
3. Click **"Action Case"** button
4. Modal opens - Fill out:
   - Assign to: **Chief Auditor**
   - Priority: **Critical**
   - Status: **➡️ Escalated for Review**
   - Notes:
     ```
     Multiple red flags detected: (1) Price 3.5σ above department mean,
     (2) Vendor relationship evidence (shared directors with 2 bidders),
     (3) Repeated winner pattern (70% of recent contracts).
     Recommend formal ACB investigation.
     ```
   - Rationale:
     ```
     Critical risk indicators warrant criminal investigation. Potential
     collusion scheme identified. Evidence suggests coordinated bidding.
     ```
   - Reviewer Feedback:
     ```
     Concur with escalation. Cross-reference with ongoing ACB Case #2024-156.
     ```
5. Click **"Commit to Ledger"**
6. Tender moves to **ESCALATED TO ACB** tab

## ✅ **Summary**

**What's Working:**
- ✅ Backend API running (localhost:8000)
- ✅ Frontend UI running (localhost:3000)
- ✅ Database connected with 1,008 tenders
- ✅ Sample data across all statuses
- ✅ Investigation workflow modal implemented
- ✅ Audit trail with SHA-256 hash chain

**Current Data:**
- 993 tenders awaiting review (FLAGGED_FOR_AUDIT)
- 5 tenders under active investigation
- 2 tenders escalated to ACB
- 8 tenders cleared

**Next Steps:**
1. Open http://localhost:3000/review
2. Click status tabs to see different cases
3. Click "Action Case" on any tender
4. Fill out the investigation modal
5. Commit changes to ledger

**Need Help?**
- Check `BACKEND_FIXES_SUMMARY.md` for detailed backend info
- Run `docker logs tenderguard_backend` for backend logs
- Run `docker logs tenderguard_frontend` for frontend logs
- Open browser DevTools (F12) for client-side debugging
