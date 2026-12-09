// ─── Auth ────────────────────────────────────────────────────────────────────

export type UserRole = "admin" | "auditor";

export interface AuthUser {
  id: string; name: string; email: string;
  role: UserRole; token?: string;
}

// ─── Enums ────────────────────────────────────────────────────────────────────

export type RiskCategory = "low" | "medium" | "high" | "critical";
export type TenderStatus = "open" | "closed" | "awarded" | "cancelled";
export type ReviewStatus = "pending" | "reviewed" | "escalated";
export type TenderCategory =
  | "construction" | "it_services" | "consulting" | "supplies"
  | "healthcare" | "infrastructure" | "education" | "defence" | "other";

// ─── Tender ───────────────────────────────────────────────────────────────────

export interface TenderListItem {
  id: number; title: string;
  department?: string; estimated_value?: number; currency: string;
  category?: TenderCategory;
  deadline?: string; status: TenderStatus;
  risk_score?: number;   // 0–1 or 0-100
  created_at?: string;
}

export interface NLPResult {
  vendor_names: string[]; amounts: string[];
  dates: string[]; departments: string[]; summary: string;
}

export interface TenderRead extends TenderListItem {
  category?: TenderCategory; description?: string;
  source_document_url?: string; published_date?: string;
  extracted_text?: string; extraction_method?: string;
  nlp_summary?: string; nlp_result?: NLPResult;
  anomaly_flags?: string; updated_at?: string;
}

export type TenderCreate = Pick<TenderRead,
  "title" | "department" | "estimated_value" | "currency" |
  "published_date" | "deadline" | "category" | "description" |
  "source_document_url" | "status"
>;

// ─── Bid ─────────────────────────────────────────────────────────────────────

export interface Bid {
  id: number; tender_id: number; vendor_id: number;
  bid_amount: number; submission_date?: string;
  is_winner: boolean; technical_score?: number; financial_score?: number;
  created_at?: string;
}

export interface BidHistoryItem {
  date: string;
  vendor_name: string;
  bid_amount: number;
  is_winner: boolean;
  tender_id: number;
  tender_title: string;
}

// ─── Vendor ───────────────────────────────────────────────────────────────────

export interface Vendor {
  id: number; name: string; registration_number: string;
  address?: string; incorporation_date?: string;
  directors: string[]; contact_email?: string; created_at?: string;
}

export interface VendorSummary extends Vendor {
  total_bids: number; wins: number; win_rate: number;
  risk_category?: string;
  max_risk_score?: number;
  risk_rank?: number | null;
  ownership_verified?: boolean;
  ownership_status?: "verified_connected" | "verified_independent" | "unverified";
  flagged_ties_count?: number;
  total_awarded_value?: number;
  department_concentration?: {
    hhi: number;
    top_department?: string | null;
    top_department_share_pct: number;
    departments: Array<{
      department: string;
      bids: number;
      wins: number;
      share_pct: number;
    }>;
  };
}

export interface VendorBidOut {
  bid_id: number; tender_id: number; tender_title: string;
  tender_category?: string;
  tender_department?: string;
  bid_amount: number; is_winner: boolean;
  submission_date?: string;
  risk_score?: number; risk_category?: RiskCategory;
}

export interface TenderSimilarity {
  tender_id: number;
  tender_title: string;
  department?: string;
  category?: string;
  similarity_score: number;
  is_duplicate_suspect: boolean;
  common_terms: string[];
}

// ─── Vendor Relationship ─────────────────────────────────────────────────────

export type RelationshipType =
  | "shared_director" | "shared_address"
  | "shared_bank_account" | "co_bid_history";

export interface VendorRelationship {
  id: number; vendor_a_id: number; vendor_b_id: number;
  relationship_type: RelationshipType; confidence_score: number;
  first_observed?: string; last_observed?: string;
  other_vendor_name?: string;
}

// ─── Risk Assessment & Explanation ───────────────────────────────────────────

export interface FactorBreakdown {
  factor: string; label: string; sub_score: number; weight: number;
  contribution: number; description: string; is_primary: boolean;
}

export interface ExplanationResult {
  composite_score: number; risk_category: RiskCategory;
  factor_breakdown: FactorBreakdown[];
  summary_sentence: string; flagged_factors: string[];
}

export interface RiskAssessment {
  id: number; tender_id: number;
  risk_score: number; risk_category: RiskCategory;
  model_version: string;
  explanation_json?: {
    composite_score?: number; risk_category?: RiskCategory;
    sub_scores?: Record<string, number>;
    weights?: Record<string, number>;
    detail?: Record<string, Record<string, unknown>>;
  };
  explanation?: ExplanationResult;
  review_status?: ReviewStatus; notes?: string;
  scored_at?: string;
}

// ─── Analytics & Ingestion ───────────────────────────────────────────────────

export interface AnalyticsSummary {
  total_tenders: number;
  total_bids: number;
  total_vendors: number;
  high_risk_count: number;
  critical_risk_count: number;
  unscored_count?: number;
  avg_risk_score: number;
  active_investigations: number;
  potential_cartel_rings: number;
}

export interface TrendsPoint {
  month: string;
  total_tenders: number;
  flagged_tenders: number;
  avg_score: number;
}

export interface TrendsResponse {
  points: TrendsPoint[];
  summary: string;
}

export interface VendorLeaderboardEntry {
  vendor_id: number;
  vendor_name: string;
  total_bids: number;
  wins: number;
  win_rate: number;
  total_won_amount: number;
  flagged_ties_count: number;
  risk_level: RiskCategory;
}

export interface SimilarCase {
  tender_id: number;
  title: string;
  department?: string;
  risk_score: number;
  risk_category?: string;
  summary_sentence?: string;
  diff: number;
}

export type IngestSheetType =
  | "tenders"
  | "bids"
  | "vendors"
  | "vendor_relationships"
  | "historical_awards"
  | "boq_items"
  | "multi_sheet"
  | "pdf"
  | "auto";

export interface IngestSummary {
  source_file: string;
  total_rows: number;
  accepted_tenders: number;
  accepted_bids: number;
  accepted_vendors: number;
  accepted_relationships?: number;
  quarantined_rows: number;
  quarantine_ids: number[];
  errors: string[];
  analysis?: Record<string, any>;
  activity_id?: number;
  batch_id?: string;
  file_hash?: string;
  provenance?: string;
  status?: string;
  progress_pct?: number;
  duplicate_skipped?: boolean;
}

export interface IngestHistoryItem {
  id: number;
  batch_id?: string;
  source_file: string;
  sheet: string;
  file_hash?: string;
  provenance?: string;
  status?: string;
  progress_pct?: number;
  total_rows: number;
  accepted_tenders: number;
  accepted_bids: number;
  accepted_vendors: number;
  accepted_relationships?: number;
  quarantined_rows: number;
  quarantine_ids: number[];
  analysis?: Record<string, any>;
  created_at: string;
  actor: string;
}

export interface IngestPreviewResponse {
  filename: string;
  kind: string;
  sheet_type: string;
  available_sheets: string[];
  total_rows: number;
  columns: string[];
  expected_columns: string[];
  required_columns: string[];
  missing_required_columns: string[];
  suggested_mapping: Record<string, string>;
  sample_rows: Record<string, any>[];
  file_hash: string;
  already_imported: boolean;
  existing_batch_id?: string | null;
}

export interface PdfFieldCandidate {
  field: string;
  value: any;
  confidence: number;
  source_text: string;
  page?: number | null;
}

export interface PdfPreviewResponse {
  filename: string;
  file_hash: string;
  file_size_bytes: number;
  extraction_method: string;
  pages: number;
  error?: string | null;
  fields: PdfFieldCandidate[];
  nlp_summary: string;
  text_preview: string;
  page_texts: Array<{ page: number; text: string }>;
  requires_manual_confirmation: boolean;
}

export interface QuarantineRecord {
  id: number;
  source_file?: string | null;
  source_row?: number | null;
  entity_type: string;
  raw_data: Record<string, any>;
  reason: string;
  reason_detail?: string | null;
  status: "pending" | "resolved" | "rejected";
  created_at?: string | null;
  resolved_at?: string | null;
}

export interface IngestStatsResponse {
  total_uploads: number;
  cumulative_rows: number;
  accepted_tenders: number;
  accepted_bids: number;
  accepted_vendors: number;
  total_quarantined: number;
  overall_quality_pct: number;
  last_upload_at?: string;
}

export interface IngestedRecordItem {
  id: number;
  title?: string;
  vendor_id?: number;
  name?: string;
  amount?: number;
  score?: number;
  status?: string;
  [key: string]: any;
}

export interface ScoringConfig {
  weights?: Record<string, number>;
  thresholds?: Record<string, number>;
  [key: string]: any;
}

// ─── Novelty 1: Collusion Graph & Temporal Drift ─────────────────────────────

export interface CollusionNode {
  id: number;
  name: string;
  reg_number: string;
  cluster_id: number;
  bids_count: number;
  wins_count: number;
  win_rate: number;
  degree: number;
  degree_centrality?: number;
  risk_score: number;
  risk_category: RiskCategory;
}

export interface CollusionLink {
  source: number;
  target: number;
  co_bid_count: number;
  weight: number;
  jaccard_similarity?: number;
  shared_director: boolean;
  shared_address: boolean;
  shared_bank: boolean;
  temporal_drift_score: number;
  is_collusive_flag: boolean;
  relationship_type?: string;
  evidence_source?: "observed" | "inferred";
  confidence?: number;
  observation_date?: string | null;
  shared_tender_ids?: number[];
}

export interface EmergingCartel {
  vendor_a: { id: number; name: string };
  vendor_b: { id: number; name: string };
  co_bid_count: number;
  drift_score: number;
  jaccard_similarity?: number;
  shared_director: boolean;
  shared_address: boolean;
  evidence_source?: string;
  risk_tier: "CRITICAL" | "HIGH";
  recommended_action: string;
}

export interface CollusionNetworkResponse {
  nodes: CollusionNode[];
  links: CollusionLink[];
  emerging_cartels: EmergingCartel[];
  total_vendors: number;
  total_edges: number;
  total_communities: number;
  emergent_cartels_count: number;
  bipartite_stats?: {
    vendor_nodes: number;
    tender_nodes: number;
    bipartite_edges: number;
    observed_edges: number;
    inferred_edges: number;
  };
  departments?: string[];
}

export interface CollusionExploreResponse {
  start_vendor_id: number;
  mode: "bfs" | "dfs";
  max_depth: number;
  traversal_order: Array<{ vendor_id: number; name: string; depth: number; parent_id?: number | null }>;
  layers: Record<string, number[]>;
  edges: CollusionLink[];
}

// ─── Novelty 2: Prescriptive Counterfactual ──────────────────────────────────

export interface CounterfactualLever {
  factor: string;
  current_sub_score: number;
  contribution: number;
  potential_mitigation_points: number;
}

export interface CounterfactualResponse {
  status: "COMPLIANT" | "NON_COMPLIANT_ACTION_REQUIRED";
  current_score: number;
  target_score: number;
  required_reduction: number;
  primary_lever?: string;
  primary_lever_label?: string;
  secondary_lever?: string;
  headline: string;
  directive: string;
  actionable_steps: string[];
  levers: CounterfactualLever[];
  simulated_params: {
    bidders_increase: number;
    price_spread_adjustment_pct: number;
    disqualify_conflicted_vendors: boolean;
    extend_notice_period_days: number;
  };
}

export interface WhatIfRecalculation {
  original_composite: number;
  simulated_composite: number;
  simulated_category: RiskCategory;
  is_compliant: boolean;
  simulated_sub_scores: Record<string, number>;
}

// ─── Novelty 3: Cross-Department Risk Contagion ──────────────────────────────

export interface ContagionCorridor {
  source: string;
  target: string;
  contagion_score: number;
  shared_vendors_count: number;
  shared_vendors: string[];
}

export interface SuperSpreaderVendor {
  vendor_id: number;
  vendor_name: string;
  average_risk: number;
  departments_count: number;
  active_departments: string[];
  exposure_tier: "CRITICAL" | "HIGH";
}

export interface ContagionMatrixRow {
  source_department: string;
  targets: Record<string, number>;
}

export interface ContagionResponse {
  departments: string[];
  matrix: ContagionMatrixRow[];
  high_risk_corridors: ContagionCorridor[];
  super_spreader_vendors: SuperSpreaderVendor[];
  systemic_fragility_index: number;
  fragility_status: "ELEVATED" | "MODERATE" | "LOW";
  summary: string;
}

// ─── Novelty 4: Bid-Rigging Simulator ────────────────────────────────────────

export interface SimulatedBid {
  vendor_name: string;
  bid_amount: number;
  is_winner: boolean;
  is_syndicate: boolean;
  anomaly_tag?: string;
}

export interface SimulatedTender {
  tender_id: number;
  title: string;
  department: string;
  budget: number;
  winning_vendor: string;
  winning_amount: number;
  bids_count: number;
  bids: SimulatedBid[];
  sub_scores: Record<string, number>;
  composite_score: number;
  status: string;
}

export interface DegradationPoint {
  noise_level: number;
  recall: number;
  roc_auc: number;
  f1_score: number;
}

export interface SimulationResult {
  scheme: string;
  scheme_name: string;
  num_vendors: number;
  num_tenders: number;
  noise_level_pct: number;
  total_simulated: number;
  total_detected: number;
  sensitivity_pct: number;
  is_calibrated: boolean;
  tenders: SimulatedTender[];
  degradation_curve: DegradationPoint[];
  summary: string;
}

// ─── Tamper-Evident Audit Ledger ──────────────────────────────────────────────

export interface AuditBlock {
  id: number;
  action: string;
  entity_type: string;
  entity_id: number;
  actor: string;
  detail: string;
  timestamp: string;
  previous_hash: string;
  current_hash: string;
}

export interface AuditLedgerResponse {
  status: string;
  is_chain_intact: boolean;
  total_blocks: number;
  head_hash: string;
  genesis_hash: string;
  last_verified_at: string;
  corrupted_block_id?: number | null;
  corruption_reason?: string | null;
  blocks: AuditBlock[];
}

// ─── Model Metadata ──────────────────────────────────────────────────────────

export interface ModelMetadata {
  model_name: string;
  model_version: string;
  trained_at?: string;
  total_records?: number;
  metrics: {
    roc_auc: number;
    precision: number;
    recall: number;
    f1_score: number;
    accuracy?: number;
    cv_f1_5fold_mean?: number;
    cv_auc_5fold_mean?: number;
  };
  confusion_matrix?: {
    true_negatives: number;
    false_positives: number;
    false_negatives: number;
    true_positives: number;
  };
  feature_importance: Record<string, number>;
  calibration?: {
    isolation_forest_contamination: number;
    repeated_winner_threshold: number;
  };
}

// ─── Review & Governance Portal ──────────────────────────────────────────────

export interface ReviewQueueItem {
  assessment_id: number;
  tender_id: number;
  reference_number?: string;
  title: string;
  tender_title?: string;
  department?: string | null;
  estimated_value?: number;
  winning_vendor?: string;
  risk_score: number;
  risk_category: RiskCategory | "insufficient_data";
  review_status: string;
  priority?: "critical" | "high" | "medium" | "low";
  assigned_to?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  decision_rationale?: string | null;
  evidence_links?: string[];
  decision_history?: Array<{
    status: string;
    priority?: string;
    assigned_to?: string | null;
    rationale?: string;
    actor: string;
    timestamp: string;
  }>;
  notes?: Array<{ text: string; author: string; created_at?: string }>;
  reviewer_notes?: string;
  generated_at?: string;
  days_ago?: number;
  due_date?: string | null;
  days_remaining?: number | null;
  is_overdue?: boolean;
  flagged_factors?: string[];
  created_at?: string;
}

export interface SpecScanResult {
  title: string;
  restrictiveness_score: number;
  is_biased: boolean;
  compliance_rating: "REJECTED_BIASED" | "WARNING_RESTRICTIVE" | "COMPLIANT_OPEN";
  flags_detected: Array<{
    rule: string;
    penalty: number;
    matches_count: number;
    remedy: string;
  }>;
  recommendation: string;
}

export interface NoteEntry {
  author: string;
  text: string;
  created_at: string;
}

export interface ActivityEntry {
  id: number;
  action: string;
  entity_type: string;
  entity_id: number;
  actor: string;
  detail: string;
  timestamp: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service?: string;
  database?: "connected" | "unreachable";
}

export interface ModelHealthResponse {
  status: "ok" | "degraded";
  xgboost_loaded: boolean;
  nlp_service_ready: boolean;
  metadata_available: boolean;
  evaluation_lab_available: boolean;
  feature_count: number;
  model_version: string;
}

export interface ApiError {
  detail: string;
}

// ─── Component Props ──────────────────────────────────────────────────────────

export interface TemporalBiddingChartProps {
  data: BidHistoryItem[];
  height?: number;
}


