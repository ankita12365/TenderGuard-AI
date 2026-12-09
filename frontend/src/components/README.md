# TenderGuard AI Component Library

## Overview

This directory contains the Phase 2 Investigation Features component library - a comprehensive collection of reusable React components designed for procurement fraud investigation and analysis.

## Directory Structure

```
components/
├── filters/              # Filter and control components
│   ├── EvidenceFilters.tsx
│   └── index.ts
├── investigation/        # Investigation workflow components
│   ├── BOQAnalysis.tsx
│   ├── ComparativeReport.tsx
│   ├── DatasetManagement.tsx
│   ├── EvidenceTimeline.tsx
│   ├── SourceReferences.tsx
│   └── index.ts
├── visualizations/       # Data visualization components
│   ├── CorporateConnectionsTimeline.tsx
│   ├── TemporalBiddingChart.tsx
│   ├── TemporalPlaybackControls.tsx
│   └── index.ts
└── Tabs.tsx             # General-purpose UI component
```

## Component Categories

### 🔍 Filter Components (`filters/`)

**Purpose:** Interactive filtering controls for narrowing down datasets and relationships.

#### EvidenceFilters
Advanced filtering interface for collusion network analysis.

**Features:**
- Relationship type toggles (shared directors, address, bank account, co-bidding)
- Confidence threshold slider (0-100%)
- Date range picker
- Collusive flag toggle
- Minimum observations slider
- Active filter count indicator
- Reset functionality

**Usage:**
```tsx
import { EvidenceFilters } from '@/components/filters';

<EvidenceFilters
  filters={filterState}
  onFilterChange={handleFilterChange}
  stats={{
    total: 150,
    filtered: 42,
    byType: { shared_directors: 28, shared_address: 14 }
  }}
/>
```

---

### 📊 Investigation Components (`investigation/`)

**Purpose:** Specialized tools for procurement investigation workflows.

#### EvidenceTimeline
Chronological visualization of investigation events.

**Features:**
- Timeline of bids, assessments, notes, status changes
- Event type categorization with icons
- Severity badges (low, medium, high, critical)
- Actor tracking
- Expandable event details
- Metadata display

**Usage:**
```tsx
import { EvidenceTimeline } from '@/components/investigation';

<EvidenceTimeline
  tenderId={123}
  events={timelineEvents}
  onEventClick={handleEventClick}
/>
```

**Backend Endpoint:** `GET /tenders/{id}/evidence-timeline`

---

#### BOQAnalysis
Bill of Quantities line-item price comparison.

**Features:**
- Side-by-side vendor quote comparison
- Outlier detection and highlighting
- Benchmark price calculation
- Deviation indicators (trending up/down)
- Item-level statistics
- Summary dashboard (total outliers, max deviation)

**Usage:**
```tsx
import { BOQAnalysis } from '@/components/investigation';

<BOQAnalysis
  boqItems={items}
  vendorQuotes={quotes}
  benchmarkVendorId={winnerVendorId}
/>
```

---

#### ComparativeReport
Multi-case side-by-side comparison.

**Features:**
- Comparison table (risk, value, relationships, status)
- Cross-case pattern analysis
- Repeated vendor detection
- Department frequency analysis
- Summary metrics dashboard
- Metric selector (risk/value/relationships)
- Export functionality

**Usage:**
```tsx
import { ComparativeReport } from '@/components/investigation';

<ComparativeReport
  cases={selectedCases}
  onRemoveCase={handleRemove}
  onExport={handleExport}
/>
```

---

#### SourceReferences
Automatic citation and evidence provenance tracking.

**Features:**
- APA/IEEE/Chicago citation formats
- Source type categorization (tender, vendor, relationship, assessment)
- Metadata tracking (risk score, confidence, access dates)
- Numbered reference list
- Copy citation functionality
- Filtered views by source type
- Direct links to source records

**Usage:**
```tsx
import { SourceReferences } from '@/components/investigation';

<SourceReferences
  references={citationList}
  reportTitle="Investigation Report #2024-05"
  citationStyle="apa"
/>
```

---

#### DatasetManagement
Comprehensive dataset lifecycle management.

**Features:**
- Dataset list with status indicators
- Type categorization (tender, vendor, bid, contract, mixed)
- Summary statistics dashboard
- Filtering by type and status
- Sorting (date, name, size, records)
- Processing stats (duration, errors, warnings, duplicates)
- Metadata display (source, date range, departments)
- Version tracking
- Action buttons (view, export, reprocess, delete)

**Usage:**
```tsx
import { DatasetManagement } from '@/components/investigation';

<DatasetManagement
  datasets={uploadedDatasets}
  onDelete={handleDelete}
  onReprocess={handleReprocess}
  onDownload={handleDownload}
  onView={handleView}
/>
```

---

### 📈 Visualization Components (`visualizations/`)

**Purpose:** Interactive data visualizations and temporal analysis.

#### TemporalBiddingChart
Time-series analysis of vendor bidding patterns.

**Features:**
- Quarterly win rate line chart
- Bid count overlay
- Price positioning area chart (deviation from estimates)
- Department frequency bar chart
- Summary statistics (total bids, wins, win rate, trend)
- Trend comparison (first half vs second half)
- Automated insights generation

**Usage:**
```tsx
import { TemporalBiddingChart } from '@/components/visualizations';

<TemporalBiddingChart
  vendorId={456}
  bidHistory={historicalBids}
  timeRange={{ start: '2020-01-01', end: '2024-12-31' }}
/>
```

---

#### CorporateConnectionsTimeline
Corporate structure evolution tracking.

**Features:**
- Current structure summary cards
- Parent company tracking
- UBO (Ultimate Beneficial Owner) history
- Registered address changes
- Subsidiary additions with ownership %
- Director changes
- Visual change indicators (old → new)
- Severity badges for high-risk changes
- Shell company detection guidance

**Usage:**
```tsx
import { CorporateConnectionsTimeline } from '@/components/visualizations';

<CorporateConnectionsTimeline
  vendorId={789}
  currentStructure={structure}
  events={corporateEvents}
/>
```

---

#### TemporalPlaybackControls
Frame-by-frame temporal analysis controls.

**Features:**
- Play/pause animation
- Timeline slider with progress visualization
- Skip to start/end
- Previous/next frame navigation
- Playback speed controls (0.5x, 1x, 2x)
- Current date display
- Checkpoint counter
- Statistics dashboard (total events, visible events, new connections)
- Touch-friendly controls

**Usage:**
```tsx
import { TemporalPlaybackControls } from '@/components/visualizations';

<TemporalPlaybackControls
  isPlaying={playbackState.isPlaying}
  onPlayPause={togglePlayback}
  currentDate={currentDate}
  onDateChange={handleDateChange}
  dateRange={{ min: '2020-01-01', max: '2024-12-31' }}
  speed={playbackSpeed}
  onSpeedChange={handleSpeedChange}
  stats={{ total: 150, visible: 42, newConnections: 7 }}
/>
```

---

### 🎨 General UI Components

#### Tabs
Reusable tabbed interface component.

**Features:**
- Clean tab navigation
- Active state styling
- Badge support
- Keyboard navigation
- Responsive design

**Usage:**
```tsx
import Tabs from '@/components/Tabs';

<Tabs
  tabs={[
    { id: 'timeline', label: 'Timeline', content: <EvidenceTimeline /> },
    { id: 'boq', label: 'BOQ Analysis', content: <BOQAnalysis /> }
  ]}
  defaultTab="timeline"
/>
```

---

## Import Patterns

### Individual Component Import
```tsx
import { EvidenceFilters } from '@/components/filters';
import { BOQAnalysis, EvidenceTimeline } from '@/components/investigation';
import { TemporalBiddingChart } from '@/components/visualizations';
```

### Direct Import (Alternative)
```tsx
import EvidenceFilters from '@/components/filters/EvidenceFilters';
import BOQAnalysis from '@/components/investigation/BOQAnalysis';
```

---

## Integration Guide

### Target Pages for Integration

1. **TenderDetail Page**
   - `EvidenceTimeline` - Show investigation event history
   - `BOQAnalysis` - Compare vendor quotes for line items
   - `Tabs` - Organize detail sections

2. **VendorProfile Page**
   - `TemporalBiddingChart` - Display bidding patterns over time
   - `CorporateConnectionsTimeline` - Track corporate structure changes

3. **CollusionNetwork Page**
   - `TemporalPlaybackControls` - Enable frame-by-frame relationship analysis
   - `EvidenceFilters` - Filter network graph by relationship type/confidence

4. **Reports Page**
   - `ComparativeReport` - Multi-case comparison analysis
   - `SourceReferences` - Citation management for investigation reports

5. **Upload Page**
   - `DatasetManagement` - View and manage uploaded datasets

---

## Design Principles

### 1. Reusability
Components accept data via props and emit events via callbacks. No hard-coded API calls or global state dependencies.

### 2. Composability
Components can be mixed and matched. Example: Use `EvidenceFilters` with any list/graph component.

### 3. Consistency
All components follow the TenderGuard AI design system:
- Dark mode support via Tailwind dark: variants
- Consistent color palette (indigo, purple, rose, amber, emerald)
- Motion animations via Framer Motion
- Lucide React icons

### 4. Accessibility
- Semantic HTML
- ARIA labels where appropriate
- Keyboard navigation support
- Touch-friendly controls

### 5. Performance
- Memoization with `useMemo` for expensive computations
- AnimatePresence for smooth enter/exit animations
- Lazy rendering for large datasets

---

## TypeScript Types

All components export their prop types for type safety:

```tsx
import type { 
  EvidenceFiltersProps,
  BOQAnalysisProps,
  TemporalBiddingChartProps 
} from '@/components/investigation';
```

---

## Styling

Components use:
- **Tailwind CSS** for utility-first styling
- **Framer Motion** for animations (`motion` components, `whileTap`, `AnimatePresence`)
- **Custom CSS classes** from `index.css`:
  - `.card-elevated` - Elevated card with shadow
  - `.btn-primary` / `.btn-secondary` - Button styles
  - Dark mode classes (`dark:bg-navy-900`, `dark:text-white`)

---

## Testing Checklist

Before integration:
- [ ] Component renders with sample data
- [ ] Props validation works correctly
- [ ] Callbacks fire on user interaction
- [ ] Dark mode styling is correct
- [ ] Responsive breakpoints work (mobile, tablet, desktop)
- [ ] Animations are smooth
- [ ] TypeScript types are correct
- [ ] No console errors/warnings

---

## Future Enhancements

Potential additions for Phase 3:
- Real-time data streaming for live investigations
- Advanced filtering with query builder UI
- Export to PDF/Word for reports
- Collaborative features (comments, annotations)
- Machine learning insights integration
- Custom visualization builder
- Mobile-optimized layouts

---

## Maintenance

**Code Owners:** TenderGuard AI Frontend Team

**Last Updated:** Phase 2 Implementation (2024)

**Dependencies:**
- React 18+
- TypeScript 5+
- Framer Motion 11+
- Lucide React 0.index+
- Tailwind CSS 3+
- React Router DOM 6+

---

## Questions?

For component API details, see the TypeScript interfaces exported from each component file.

For integration examples, see the page enhancement roadmap at `docs/PAGE_ENHANCEMENT_ROADMAP.md`.
