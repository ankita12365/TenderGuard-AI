# TenderGuard AI - Page Enhancement Roadmap

## Architecture Principle
**18 pages is sufficient. No new pages needed.**  
Integrate new algorithms, visualizations, and features into existing pages rather than creating separate components for every feature.

---

## Existing Page Structure (18 Pages)

### Core Intelligence (6 pages)
1. **Dashboard** - System overview
2. **Tenders** - Tender list and search
3. **Tender Detail** - Individual tender investigation
4. **Vendors** - Vendor directory
5. **Vendor Profile** - Individual vendor analysis
6. **Collusion Network** - Network graph visualization

### Investigation & Workflow (2 pages)
7. **Review Queue** - Case triage and assignment
8. **Reports** - Investigation reporting

### Data & Configuration (3 pages)
9. **Upload** - Data ingestion
10. **Model Studio** - ML model testing
11. **Settings** - System configuration

### System & Audit (3 pages)
12. **Blockchain Ledger** - Audit trail
13. **Simulator** - Scenario testing
14. **Health** - System monitoring

### Research & Experimental (1 page)
15. **Department Contagion** - Research module

### Portal & Access (3 pages)
16. **Landing** - Product introduction
17. **Login** - Authentication
18. **About** - Documentation

---

## Enhancement Roadmap by Page

### 1. Dashboard Enhancement
**Current**: Basic KPI cards, risk distribution, recent tenders  
**Add**:
- **Risk Heatmap**: Geographic or departmental heat visualization
- **Period Filters**: Date range selector (last 30/90/365 days, custom)
- **Dataset Filters**: Filter by department, category, risk tier
- **Trend Charts**: Risk score trends over time
- **Alert Widgets**: High-priority cases requiring attention

**Integration Strategy**:
```typescript
// Add to Dashboard.tsx
<div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
  {/* Existing KPI cards */}
  <FilterPanel 
    onPeriodChange={...}
    onDepartmentChange={...}
    onRiskTierChange={...}
  />
  <RiskHeatmap data={filteredData} />
  <TrendChart period={selectedPeriod} />
</div>
```

---

### 2. Tenders List Enhancement
**Current**: Table view with search and risk badges  
**Add**:
- **Side-by-Side Comparison**: Select 2-3 tenders to compare
- **Advanced Filters**: 
  - Price range slider
  - Risk score range
  - Department multi-select
  - Date range picker
  - Winner/status filters
- **Similarity Clustering**: Group similar tenders
- **Export Options**: CSV/Excel export with filters applied

**Integration Strategy**:
```typescript
// Add to Tenders.tsx
const [compareMode, setCompareMode] = useState(false);
const [selectedForCompare, setSelectedForCompare] = useState<number[]>([]);

<div className="flex justify-between mb-4">
  <AdvancedFilterPanel onFilterChange={...} />
  <button onClick={() => setCompareMode(!compareMode)}>
    {compareMode ? 'Exit Compare' : 'Compare Tenders'}
  </button>
</div>

{compareMode && selectedForCompare.length >= 2 && (
  <TenderComparisonModal tenderIds={selectedForCompare} />
)}
```

---

### 3. Tender Detail Enhancement
**Current**: Basic tender info, bids table, risk assessment, notes  
**Add**:
- **Evidence Timeline**: Chronological view of all evidence
  - Bid submissions
  - Risk assessments
  - Audit notes
  - Status changes
  - Related vendor relationships
- **BOQ Analysis**: Bill of Quantities comparison (if available)
  - Line item price comparison across bids
  - Outlier detection per item
  - Cost breakdown visualization
- **Investigation Assistant**: AI-powered suggestions
  - Similar historical cases
  - Recommended next steps
  - Evidence checklist
  - Witness/document recommendations

**Integration Strategy**:
```typescript
// Add tabs to TenderDetail.tsx
<Tabs>
  <Tab label="Overview">{/* Existing content */}</Tab>
  <Tab label="Evidence Timeline">
    <EvidenceTimeline tenderId={tenderId} />
  </Tab>
  <Tab label="BOQ Analysis">
    <BOQComparisonTable bids={bids} />
  </Tab>
  <Tab label="Investigation">
    <InvestigationAssistant 
      tender={tender}
      similarCases={similarCases}
    />
  </Tab>
</Tabs>
```

---

### 4. Vendors List Enhancement
**Current**: Vendor cards with basic stats  
**Add**:
- **Risk Ranking Table**: Sortable by risk score, win rate, flagged ties
- **Ownership Verification Status**: 
  - Verified checkmark
  - Pending review icon
  - Flagged for investigation
- **Relationship Matrix**: Quick view of inter-vendor connections
- **Industry Clustering**: Group vendors by category/industry
- **Watchlist**: Bookmark vendors for monitoring

**Integration Strategy**:
```typescript
// Add to Vendors.tsx
<div className="mb-6">
  <div className="flex gap-4">
    <select onChange={e => setSortBy(e.target.value)}>
      <option value="risk">Risk Score</option>
      <option value="winRate">Win Rate</option>
      <option value="flagged">Flagged Ties</option>
      <option value="concentration">HHI</option>
    </select>
    <VerificationStatusFilter onChange={...} />
  </div>
</div>

<VendorRankingTable 
  vendors={sortedVendors}
  sortBy={sortBy}
  showVerificationStatus={true}
/>
```

---

### 5. Vendor Profile Enhancement
**Current**: Basic info, HHI analysis, bid history, relationship network  
**Add**:
- **Temporal Bidding Patterns**: 
  - Win rate over time (line chart)
  - Bidding frequency by quarter
  - Price positioning trends
  - Seasonal patterns
- **Corporate Connections**: 
  - Parent/subsidiary relationships
  - Ultimate beneficial owners (UBO)
  - Cross-directorship timeline
  - Address history changes
- **Peer Comparison**: Compare to similar-sized vendors
- **Red Flag Indicators**: Visual alert badges for concerning patterns

**Integration Strategy**:
```typescript
// Add to VendorProfile.tsx (after HHI section)
<div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
  <TemporalBiddingChart 
    vendorId={vendorId}
    bids={bids}
    timeRange={timeRange}
  />
  <CorporateConnectionsGraph 
    vendorId={vendorId}
    relationships={rels}
    historicalData={history}
  />
</div>

<RedFlagIndicators 
  winRate={vendor.win_rate}
  hhi={vendor.department_concentration.hhi}
  flaggedTies={rels.length}
/>
```

---

### 6. Collusion Network Enhancement
**Current**: Static force-directed graph with vendor relationships  
**Add**:
- **Temporal Graph Playback**: 
  - Timeline slider to show network evolution
  - Play/pause animation of relationship formation
  - Highlight new connections over time
- **Evidence Filters**: 
  - Filter by relationship type (directors, address, bank account)
  - Confidence threshold slider
  - Date range filter
  - Department filter
- **Subgraph Extraction**: Select and export specific clusters
- **Path Analysis**: Find shortest path between two vendors

**Integration Strategy**:
```typescript
// Add to CollusionNetwork.tsx
<div className="space-y-4">
  <div className="flex items-center gap-4">
    <TemporalPlaybackControls 
      minDate={minDate}
      maxDate={maxDate}
      currentDate={currentDate}
      onDateChange={setCurrentDate}
      onPlay={handlePlay}
    />
    <EvidenceFilters 
      relationshipTypes={relTypes}
      minConfidence={minConfidence}
      onFilterChange={updateFilters}
    />
  </div>
  
  <ForceDirectedGraph 
    nodes={filteredNodes}
    edges={filteredEdges}
    timePoint={currentDate}
    highlightNew={true}
  />
  
  <PathAnalysisTool 
    graph={graph}
    onPathFound={highlightPath}
  />
</div>
```

---

### 7. Review Queue Enhancement
**Current**: Priority queue with tender cards, status updates  
**Add**:
- **Case Deadlines**: 
  - Due date indicators
  - Overdue alerts (red badges)
  - Days remaining countdown
- **Assignments**: 
  - Assign to specific auditors
  - Team workload balancing
  - Reassignment workflow
- **Investigation Priorities**: 
  - P1 (Critical) / P2 (High) / P3 (Medium) / P4 (Low)
  - Auto-prioritization based on risk + value
  - Manual priority override
- **Case Notes**: Threaded comments per case
- **Workflow Status**: Not Started → In Progress → Review → Closed

**Integration Strategy**:
```typescript
// Add to ReviewQueue.tsx
<div className="mb-6">
  <div className="flex items-center gap-4">
    <PriorityFilter onChange={setPriorityFilter} />
    <AssignmentFilter onChange={setAssigneeFilter} />
    <DeadlineFilter onChange={setDeadlineFilter} />
  </div>
</div>

{items.map(item => (
  <CaseCard 
    key={item.tender_id}
    item={item}
    deadline={item.deadline}
    priority={item.priority}
    assignee={item.assigned_to}
    onAssign={handleAssign}
    onPriorityChange={handlePriorityChange}
    onStatusChange={handleStatusChange}
  />
))}
```

---

### 8. Reports Enhancement
**Current**: Report generation and listing  
**Add**:
- **Comparative Investigation Reports**: 
  - Compare multiple cases side-by-side
  - Pattern analysis across cases
  - Cross-reference evidence
- **Source References**: 
  - Automatic citation of data sources
  - Evidence provenance tracking
  - Tender/vendor references with links
- **Report Templates**: 
  - Executive summary
  - Detailed technical analysis
  - Court evidence format
  - Internal audit format
- **Export Options**: PDF, DOCX, CSV data export

**Integration Strategy**:
```typescript
// Add to Reports.tsx
<div className="space-y-6">
  <ReportTypeSelector 
    templates={reportTemplates}
    onSelect={setSelectedTemplate}
  />
  
  <ComparativeCaseSelector 
    cases={investigatedCases}
    selected={selectedCases}
    onSelect={updateSelectedCases}
  />
  
  <ReportGenerator 
    template={selectedTemplate}
    cases={selectedCases}
    includeSourceReferences={true}
    exportFormat={exportFormat}
  />
  
  <SourceReferenceManager 
    report={currentReport}
    citations={citations}
  />
</div>
```

---

### 9. Upload Enhancement
**Current**: CSV/Excel upload with preview and validation  
**Add**:
- **Dataset Management**: 
  - View all ingested datasets
  - Dataset metadata (source, date, row count)
  - Re-process or delete datasets
  - Dataset versioning
- **Additional Templates**: 
  - Vendor relationships template
  - Historical awards template
  - BOQ (Bill of Quantities) template
  - Custom field mapping guide
- **Import History**: Dashboard of all imports with status
- **Data Quality Metrics**: Preview of validation results before commit

**Integration Strategy**:
```typescript
// Add to Upload.tsx (new tabs)
<Tabs>
  <Tab label="Upload New">
    {/* Existing upload interface */}
  </Tab>
  <Tab label="Manage Datasets">
    <DatasetManagementTable 
      datasets={allDatasets}
      onDelete={handleDelete}
      onReprocess={handleReprocess}
    />
  </Tab>
  <Tab label="Templates">
    <TemplateLibrary 
      templates={allTemplates}
      onDownload={handleDownloadTemplate}
    />
  </Tab>
  <Tab label="Import History">
    <ImportHistoryList jobs={importJobs} />
  </Tab>
</Tabs>
```

---

### 10. Model Studio Enhancement
**Current**: Basic scenario testing with what-if analysis  
**Add**:
- **Larger Independent Scenario Evaluation**: 
  - Batch scenario testing (upload CSV of scenarios)
  - Sensitivity analysis (vary multiple parameters)
  - Monte Carlo simulation mode
- **Model Comparison**: 
  - Compare different model versions
  - A/B testing results
  - Performance metrics dashboard
- **Feature Importance**: Visualize which factors drive predictions
- **Calibration Analysis**: Plot predicted vs actual risk

**Integration Strategy**:
```typescript
// Add to ModelStudio.tsx
<Tabs>
  <Tab label="Single Scenario">
    {/* Existing what-if interface */}
  </Tab>
  <Tab label="Batch Testing">
    <BatchScenarioUpload 
      onUpload={handleBatchUpload}
      onRun={runBatchScenarios}
    />
    <BatchResultsTable results={batchResults} />
  </Tab>
  <Tab label="Model Comparison">
    <ModelVersionSelector models={availableModels} />
    <ComparisonMetricsTable metrics={comparisonResults} />
  </Tab>
  <Tab label="Feature Analysis">
    <FeatureImportanceChart model={selectedModel} />
    <CalibrationPlot predictions={predictions} actuals={actuals} />
  </Tab>
</Tabs>
```

---

### 11. Blockchain Ledger Enhancement
**Current**: Audit log with hash chain verification  
**Add**:
- **Evidence Preservation**: 
  - Link specific evidence to audit blocks
  - Document hash storage
  - File integrity verification
- **Integrity Verification**: 
  - Scheduled automatic verification
  - Verification history log
  - Tamper detection alerts
- **Export Options**: Export verified audit trail for legal purposes
- **Block Explorer**: Detailed view of each block's contents

**Integration Strategy**:
```typescript
// Add to BlockchainLedger.tsx
<div className="space-y-6">
  <IntegrityStatus 
    lastVerified={lastVerifiedAt}
    chainValid={isChainValid}
    totalBlocks={blockCount}
    onVerify={triggerVerification}
  />
  
  <EvidenceLinker 
    selectedBlock={selectedBlock}
    linkedEvidence={evidence}
    onLinkEvidence={handleLinkEvidence}
  />
  
  <BlockExplorer 
    blocks={blocks}
    onSelectBlock={setSelectedBlock}
    showDetails={true}
  />
  
  <AuditExportTool 
    dateRange={dateRange}
    format={exportFormat}
    includeVerification={true}
  />
</div>
```

---

### 12. Simulator Enhancement
**Current**: Basic bid rigging scenario simulation  
**Add**:
- **Controlled Testing**: 
  - Predefined test scenarios library
  - Scenario templates (cover bidding, bid rotation, market allocation)
  - Expected vs actual result comparison
- **Configurable Scenarios**: 
  - Adjust vendor count
  - Configure collusion probability
  - Set price deviation ranges
  - Control detection algorithms
- **Result Visualization**: 
  - Before/after network graphs
  - Detection rate metrics
  - False positive/negative analysis

**Integration Strategy**:
```typescript
// Add to Simulator.tsx
<div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
  <ScenarioLibrary 
    templates={scenarioTemplates}
    onSelect={loadScenario}
  />
  
  <ScenarioConfigurator 
    scenario={currentScenario}
    onUpdate={updateScenario}
    parameters={configurableParams}
  />
  
  <SimulationResults 
    beforeState={beforeState}
    afterState={afterState}
    detectionMetrics={metrics}
    visualization={<NetworkComparison />}
  />
</div>
```

---

### 13. Department Contagion
**Current Status**: Experimental research module  
**Recommendation**: Retain as-is for academic research, no immediate enhancements needed.  
**Future**: May evolve into risk propagation analysis in production systems.

---

### 14. Settings Enhancement
**Current**: Basic settings placeholder  
**Add**:
- **Risk Configuration**: 
  - Adjust risk score thresholds (low/medium/high/critical)
  - Configure algorithm weights
  - Set detection sensitivities
- **Permissions**: 
  - User role management
  - Feature access control
  - Data access policies
- **Model Settings**: 
  - Select active model version
  - Configure retraining schedule
  - Set batch scoring frequency
- **Notification Preferences**: Email/SMS alerts for high-risk cases

**Integration Strategy**:
```typescript
// Add to Settings.tsx
<Tabs>
  <Tab label="Risk Configuration">
    <RiskThresholdEditor 
      thresholds={riskThresholds}
      onUpdate={updateThresholds}
    />
    <AlgorithmWeightsEditor 
      weights={algorithmWeights}
      onUpdate={updateWeights}
    />
  </Tab>
  <Tab label="Permissions">
    <UserRoleManager 
      users={allUsers}
      roles={roles}
      onUpdate={updateUserRole}
    />
  </Tab>
  <Tab label="Model Settings">
    <ModelVersionSelector 
      activeModel={activeModel}
      availableModels={models}
      onSelect={setActiveModel}
    />
    <ScoringScheduleConfig schedule={schedule} />
  </Tab>
  <Tab label="Notifications">
    <NotificationPreferences 
      preferences={userPreferences}
      onUpdate={updatePreferences}
    />
  </Tab>
</Tabs>
```

---

### 15. Health Enhancement
**Current**: Basic health check  
**Add**:
- **API Health**: Endpoint response times, error rates
- **Database Health**: Connection pool status, query performance
- **Model Availability**: Model loaded status, prediction latency
- **System Metrics**: CPU, memory, disk usage
- **Scheduled Jobs**: Background task status
- **Alert History**: Recent system alerts

**Integration Strategy**:
```typescript
// Add to Health.tsx
<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
  <HealthMetricCard 
    title="API Health"
    status={apiHealth}
    metrics={apiMetrics}
  />
  <HealthMetricCard 
    title="Database"
    status={dbHealth}
    metrics={dbMetrics}
  />
  <HealthMetricCard 
    title="ML Models"
    status={modelHealth}
    metrics={modelMetrics}
  />
  <HealthMetricCard 
    title="System Resources"
    status={systemHealth}
    metrics={systemMetrics}
  />
  <HealthMetricCard 
    title="Background Jobs"
    status={jobHealth}
    metrics={jobMetrics}
  />
  <HealthMetricCard 
    title="Alert History"
    status={alertHealth}
    metrics={alertMetrics}
  />
</div>
```

---

### 16. About Enhancement
**Current**: Basic about page  
**Add**:
- **Methodology**: 
  - Detailed algorithm explanations
  - Risk scoring formula documentation
  - Detection technique descriptions
- **Limitations**: 
  - Known false positive scenarios
  - Data quality requirements
  - Scope boundaries
- **Dataset Attribution**: 
  - Data sources and provenance
  - Citation requirements
  - Licensing information
- **Academic References**: Papers, standards, regulations

**Integration Strategy**:
```typescript
// Add to About.tsx
<Tabs>
  <Tab label="Overview">
    {/* Existing overview content */}
  </Tab>
  <Tab label="Methodology">
    <MethodologyDocumentation 
      algorithms={detectionAlgorithms}
      riskFormula={riskScoringFormula}
    />
  </Tab>
  <Tab label="Limitations">
    <LimitationsDisclosure 
      knownIssues={knownLimitations}
      dataRequirements={dataQualityReqs}
    />
  </Tab>
  <Tab label="Data Sources">
    <DatasetAttribution 
      sources={dataSources}
      citations={requiredCitations}
      licenses={dataLicenses}
    />
  </Tab>
  <Tab label="References">
    <AcademicReferences papers={references} />
  </Tab>
</Tabs>
```

---

### 17. Landing Enhancement
**Current**: Basic landing page  
**Add**:
- **Professional Product Description**: 
  - Value proposition
  - Key features overview
  - Use case scenarios
- **Demo Access**: Clear call-to-action
- **Case Studies**: Success stories (if available)
- **System Requirements**: Deployment prerequisites

**Integration Strategy**:
```typescript
// Update Landing.tsx
<sections>
  <HeroSection 
    title="TenderGuard AI"
    tagline="Procurement Intelligence & Corruption Risk Detection"
    cta={<DemoButton />}
  />
  <FeaturesSection features={keyFeatures} />
  <UseCasesSection cases={useCases} />
  <HowItWorksSection steps={workflow} />
  {caseStudies.length > 0 && (
    <CaseStudiesSection studies={caseStudies} />
  )}
  <RequirementsSection requirements={systemReqs} />
</sections>
```

---

### 18. Login Enhancement
**Current**: Basic login form with demo credentials  
**Add**:
- **Secure Authentication**: 
  - Password strength indicator
  - Two-factor authentication option (future)
  - Account lockout after failed attempts
- **Appropriate Role Access**: 
  - Clear role descriptions
  - Permission-based UI (hide admin features from non-admins)
- **Session Management**: Active sessions list, logout from all devices
- **Password Reset**: Forgot password workflow (future)

**Integration Strategy**:
```typescript
// Update Login.tsx
<LoginForm>
  <EmailField />
  <PasswordField 
    showStrengthIndicator={true}
    minLength={12}
  />
  <TwoFactorField 
    enabled={user2FAEnabled}
    onVerify={verify2FA}
  />
  <SessionOptions>
    <RememberMe />
    <TrustedDevice />
  </SessionOptions>
  <LoginButton 
    disabled={!isFormValid}
    loading={isLoggingIn}
  />
  <ForgotPasswordLink />
</LoginForm>
```

---

## Implementation Priorities

### Phase 1: High-Value Quick Wins (1-2 weeks)
- Dashboard period filters and risk heatmap
- Tender comparison mode
- Vendor risk ranking table
- Review queue deadlines and priorities
- Settings risk configuration

### Phase 2: Investigation Features (2-3 weeks)
- Tender Detail evidence timeline
- Vendor Profile temporal patterns
- Collusion Network temporal playback
- Reports comparative analysis
- Upload dataset management

### Phase 3: Advanced Analytics (3-4 weeks)
- BOQ analysis
- Investigation assistant
- Path analysis in network
- Model Studio batch testing
- Blockchain evidence linking

### Phase 4: Polish & Production (1-2 weeks)
- Performance optimization
- Mobile responsiveness
- Accessibility improvements
- Security hardening
- Documentation updates

---

## Development Guidelines

### Integration Pattern
```typescript
// GOOD: Add features to existing pages
<ExistingPage>
  <ExistingFeature1 />
  <ExistingFeature2 />
  <NewFeature />  {/* Integrated seamlessly */}
</ExistingPage>

// BAD: Create new page for every feature
<Route path="/new-feature" element={<NewFeaturePage />} />
```

### Component Organization
```
src/
  components/          # Shared components
    filters/
      AdvancedFilterPanel.tsx
      PeriodFilter.tsx
      RiskRangeSlider.tsx
    visualizations/
      RiskHeatmap.tsx
      TemporalChart.tsx
      NetworkGraph.tsx
    investigation/
      EvidenceTimeline.tsx
      BOQAnalysis.tsx
      InvestigationAssistant.tsx
  pages/              # 18 main pages (NO MORE)
    Dashboard.tsx     # Enhanced with new components
    Tenders.tsx       # Enhanced with comparison
    ...
```

### Code Reuse
- Share components between pages (DRY principle)
- Create reusable hooks for common patterns
- Extract business logic to services
- Use TypeScript for type safety

---

## Success Metrics

### User Experience
- ✅ No page count increase (stays at 18)
- ✅ Faster task completion (fewer clicks)
- ✅ Clearer information hierarchy
- ✅ Consistent UI patterns

### Technical Quality
- ✅ Maintainable codebase
- ✅ Reusable components
- ✅ Type-safe implementation
- ✅ Performance optimized

### Product Value
- ✅ Deeper insights per page
- ✅ Better investigation workflow
- ✅ More actionable intelligence
- ✅ Production-ready security

---

## Conclusion

This roadmap enhances TenderGuard AI by **deepening existing pages** rather than expanding the page count. Each enhancement integrates naturally into the current architecture, providing investigators with more powerful tools without introducing navigation complexity.

**Key Principle**: Quality and depth over quantity. 18 well-designed pages > 50 shallow pages.

---

**Version**: 1.0  
**Last Updated**: 2024-01-15  
**Status**: Ready for implementation
