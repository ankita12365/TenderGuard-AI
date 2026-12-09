/**
 * Investigation Components
 * 
 * Specialized components for procurement investigation workflows in TenderGuard AI.
 * These components handle evidence analysis, case comparison, citation management,
 * dataset tracking, and detailed forensic analysis of tender data.
 */

export { default as EvidenceTimeline } from "./EvidenceTimeline";
export type { 
  EvidenceTimelineProps, 
  TimelineEvent 
} from "./EvidenceTimeline";

export { default as BOQAnalysis } from "./BOQAnalysis";
export type { 
  BOQAnalysisProps, 
  BOQItem, 
  VendorQuote 
} from "./BOQAnalysis";

export { default as ComparativeReport } from "./ComparativeReport";
export type { 
  ComparativeReportProps, 
  CaseData 
} from "./ComparativeReport";

export { default as SourceReferences } from "./SourceReferences";
export type { 
  SourceReferencesProps, 
  SourceReference 
} from "./SourceReferences";

export { default as DatasetManagement } from "./DatasetManagement";
export type { 
  DatasetManagementProps, 
  Dataset 
} from "./DatasetManagement";
