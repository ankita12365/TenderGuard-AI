import axios, { type AxiosError } from "axios";
import type {
  AuthUser,
  HealthResponse,
  TenderListItem, TenderRead, TenderCreate,
  RiskAssessment, ScoringConfig, RiskCategory,
  IngestSummary, IngestSheetType, ExplanationResult,
  IngestHistoryItem, IngestStatsResponse,
  AnalyticsSummary, TrendsResponse, VendorLeaderboardEntry, SimilarCase,
  VendorSummary, VendorRelationship, VendorBidOut,
  ReviewQueueItem, NoteEntry,
  CollusionNetworkResponse, EmergingCartel,
  CounterfactualResponse, WhatIfRecalculation,
  ContagionResponse, SimulationResult,
  AuditLedgerResponse, ModelMetadata, SpecScanResult,
} from "@/types";

const BASE = (import.meta as unknown as { env: Record<string, string> }).env.VITE_API_URL
  ? `${(import.meta as unknown as { env: Record<string, string> }).env.VITE_API_URL}/api/v1`
  : "/api/v1";

const client = axios.create({
  baseURL: BASE,
  headers: { "Content-Type": "application/json" },
  timeout: 30_000,
});

client.interceptors.request.use((cfg) => {
  try {
    const stored = localStorage.getItem("tg_auth_user");
    if (stored) {
      const u = JSON.parse(stored);
      if (u?.token) cfg.headers["Authorization"] = `Bearer ${u.token}`;
    }
  } catch { /* ok */ }
  return cfg;
});

function apiError(err: unknown): never {
  const e = err as AxiosError<{ detail?: string | Array<{ msg?: string }> }>;
  let msg = e.response?.data?.detail ?? e.message ?? "Unknown error";
  if (Array.isArray(msg)) {
    msg = msg.map(item => (typeof item === "object" && item && "msg" in item ? String(item.msg) : JSON.stringify(item))).join("; ");
  } else if (typeof msg !== "string") {
    msg = JSON.stringify(msg);
  }
  throw new Error(msg);
}

// ─── Auth ─────────────────────────────────────────────────────────────────────
export interface LoginResponseData {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: {
    id: string;
    name: string;
    email: string;
    role: "admin" | "auditor";
  };
}

export const loginApi = (email: string, password: string): Promise<LoginResponseData> =>
  client.post<LoginResponseData>("/auth/login", { email, password }).then(r => r.data).catch(apiError);

export const fetchMeApi = (): Promise<AuthUser> =>
  client.get<AuthUser>("/auth/me").then(r => r.data).catch(apiError);

// ─── Health ───────────────────────────────────────────────────────────────────
export const fetchHealth   = () => client.get<HealthResponse>("/health").then(r => r.data).catch(apiError);
export const fetchDbHealth = () => client.get<HealthResponse>("/health/db").then(r => r.data).catch(apiError);

// ─── Tenders ──────────────────────────────────────────────────────────────────
export const fetchTenders = (skip = 0, limit = 200, category?: string): Promise<TenderListItem[]> =>
  client.get<TenderListItem[]>("/tenders", {
    params: {
      skip,
      limit: Math.min(Math.max(limit, 1), 200),
      ...(category && category !== "all" ? { category } : {})
    }
  }).then(r => r.data).catch(apiError);

export const fetchTender = (id: number): Promise<TenderRead> =>
  client.get<TenderRead>(`/tenders/${id}`).then(r => r.data).catch(apiError);

export const createTender = (p: TenderCreate): Promise<TenderRead> =>
  client.post<TenderRead>("/tenders", p).then(r => r.data).catch(apiError);

// ─── Vendors ──────────────────────────────────────────────────────────────────
export const fetchVendors = (skip = 0, limit = 100): Promise<VendorSummary[]> =>
  client.get<VendorSummary[]>("/vendors", { params: { skip, limit: Math.min(Math.max(limit, 1), 200) } }).then(r => r.data).catch(apiError);

export const fetchVendor = (id: number): Promise<VendorSummary> =>
  client.get<VendorSummary>(`/vendors/${id}`).then(r => r.data).catch(apiError);

export const fetchVendorRelationships = (id: number): Promise<VendorRelationship[]> =>
  client.get<VendorRelationship[]>(`/vendors/${id}/relationships`).then(r => r.data).catch(apiError);

export const fetchVendorBids = (id: number): Promise<VendorBidOut[]> =>
  client.get<VendorBidOut[]>(`/vendors/${id}/bids`).then(r => r.data).catch(apiError);

// ─── Risk Assessment & Counterfactual ─────────────────────────────────────────
export const fetchTenderRisk = (tenderId: number): Promise<RiskAssessment> =>
  client.get<RiskAssessment>(`/tenders/${tenderId}/risk`).then(r => r.data).catch(apiError);

export const scoreTender = (tenderId: number): Promise<RiskAssessment> =>
  client.post<RiskAssessment>(`/score/${tenderId}`).then(r => r.data).catch(apiError);

export const fetchScoringConfig = (): Promise<ScoringConfig> =>
  client.get<ScoringConfig>("/score/config").then(r => r.data).catch(apiError);

export const fetchTenderCounterfactual = (tenderId: number): Promise<CounterfactualResponse> =>
  client.get<CounterfactualResponse>(`/tenders/${tenderId}/counterfactual`).then(r => r.data).catch(apiError);

export const simulateWhatIfRecalculation = (
  baseScores: Record<string, number>,
  adjustments: Record<string, unknown>
): Promise<WhatIfRecalculation> =>
  client.post<WhatIfRecalculation>("/score/what-if", { base_scores: baseScores, adjustments }).then(r => r.data).catch(apiError);

export const fetchModelMetadata = (): Promise<ModelMetadata> =>
  client.get<ModelMetadata>("/score/model-metadata").then(r => r.data).catch(apiError);

// ─── Novelty 1: Collusion Network & Temporal Cartel Drift ─────────────────────
export const fetchCollusionGraph = (
  department?: string,
  minCoBids = 1,
  timeDecay = true
): Promise<CollusionNetworkResponse> =>
  client.get<CollusionNetworkResponse>("/collusion/graph", {
    params: { department: department || undefined, min_co_bids: minCoBids, time_decay: timeDecay }
  }).then(r => r.data).catch(apiError);

export const fetchEmergingCartels = (): Promise<EmergingCartel[]> =>
  client.get<EmergingCartel[]>("/collusion/emerging-cartels").then(r => r.data).catch(apiError);

// ─── Novelty 3: Cross-Department Risk Contagion ───────────────────────────────
export const fetchDepartmentContagion = (): Promise<ContagionResponse> =>
  client.get<ContagionResponse>("/propagation/contagion").then(r => r.data).catch(apiError);

// ─── Novelty 4: Bid-Rigging Simulator ─────────────────────────────────────────
export const runBidRiggingSimulation = (params: {
  scheme: string;
  num_vendors: number;
  num_tenders: number;
  noise_level: number;
  department: string;
}): Promise<SimulationResult> =>
  client.post<SimulationResult>("/simulator/run", params).then(r => r.data).catch(apiError);

// ─── Novelty 5: Cryptographic Blockchain Ledger ───────────────────────────────
export const fetchAuditLedger = (limit = 50): Promise<AuditLedgerResponse> =>
  client.get<AuditLedgerResponse>("/audit/ledger", { params: { limit } }).then(r => r.data).catch(apiError);

export const verifyAuditLedger = (): Promise<{
  is_valid: boolean;
  total_blocks: number;
  head_hash: string;
  last_verified_at: string;
  corrupted_block_id?: number;
  corruption_reason?: string;
}> =>
  client.post("/audit/verify").then(r => r.data).catch(apiError);

export const simulateLedgerTampering = (blockId?: number): Promise<{ success: boolean; tampered_block_id?: number; message: string }> =>
  client.post("/audit/simulate-tamper", { block_id: blockId }).then(r => r.data).catch(apiError);

export const repairLedgerChain = (): Promise<{ success: boolean; repaired_blocks: number; head_hash: string }> =>
  client.post("/audit/repair").then(r => r.data).catch(apiError);

// ─── Forensic PDF Report ──────────────────────────────────────────────────────
export const getTenderReportPdfUrl = (tenderId: number, investigator = "Chief Procurement Auditor"): string =>
  `${BASE}/reports/tender/${tenderId}/pdf?investigator=${encodeURIComponent(investigator)}`;

export const downloadTenderPdfReport = async (tenderId: number, filename?: string) => {
  const resp = await client.get(`/reports/tender/${tenderId}/pdf`, { responseType: "blob" });
  const blob = new Blob([resp.data], { type: "application/pdf" });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || `TenderGuard_Audit_Dossier_TND_${tenderId}.pdf`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(url);
};

// ─── Multi-Role E-Procurement Governance Portal ───────────────────────────────
export const scanTenderSpecification = (
  title: string,
  description: string,
  estimatedValue?: number
): Promise<SpecScanResult> =>
  client.post<SpecScanResult>("/portal/authority/scan-spec", {
    title, description, estimated_value: estimatedValue
  }).then(r => r.data).catch(apiError);

export const executeBidOpeningCeremony = (
  tenderId: number,
  commissioner?: string
): Promise<{ ceremony_status: string; unsealed_bids_count: number; post_opening_risk_score: number }> =>
  client.post(`/portal/authority/tenders/${tenderId}/open-bids`, { commissioner }).then(r => r.data).catch(apiError);

export const submitSealedBid = (data: {
  tender_id: number;
  vendor_id: number;
  technical_proposal: string;
  financial_bid_amount: number;
  authorized_signer: string;
}): Promise<{ status: string; receipt_number: string; financial_hash_commitment: string }> =>
  client.post("/portal/vendor/bids/sealed", data).then(r => r.data).catch(apiError);

export const submitWhistleblowerTip = (data: {
  tender_id?: number;
  department?: string;
  subject: string;
  allegation_text: string;
  evidence_urls?: string;
}): Promise<{ status: string; tip_id: string; tracking_code: string; message: string }> =>
  client.post("/portal/public/whistleblower/tip", data).then(r => r.data).catch(apiError);

export const fetchReviewQueue = (minRisk = 50): Promise<ReviewQueueItem[]> =>
  client.get<ReviewQueueItem[]>("/portal/review-queue", { params: { min_risk: minRisk } }).then(r => r.data).catch(apiError);

export const updateTenderReviewStatus = (
  tenderId: number,
  status: string,
  caseNotes: string,
  investigator?: string
): Promise<{ tender_id: number; new_status: string }> =>
  client.post(`/portal/tenders/${tenderId}/review-status`, {
    status, case_notes: caseNotes, investigator: investigator || "Chief Auditor"
  }).then(r => r.data).catch(apiError);

export const fetchNotes = (tenderId: number): Promise<NoteEntry[]> =>
  client.get<NoteEntry[]>(`/tenders/${tenderId}/notes`).then(r => r.data).catch(apiError);

export const appendNote = (tenderId: number, note: string, _author?: string): Promise<{ tender_id: number; note_count: number }> =>
  client.patch(`/tenders/${tenderId}/notes`, { note }).then(r => r.data).catch(apiError);

// ─── Analytics ────────────────────────────────────────────────────────────────
export const fetchAnalyticsSummary = (): Promise<AnalyticsSummary> =>
  client.get<AnalyticsSummary>("/analytics/summary").then(r => r.data).catch(apiError);

export const fetchTrends = (months = 12): Promise<TrendsResponse> =>
  client.get<TrendsResponse>("/analytics/trends", { params: { months } }).then(r => r.data).catch(apiError);

export const fetchVendorLeaderboard = (department?: string): Promise<VendorLeaderboardEntry[]> =>
  client.get<VendorLeaderboardEntry[]>("/analytics/vendor-leaderboard", {
    params: { department: department || undefined }
  }).then(r => r.data).catch(apiError);

export const fetchSimilarCases = (tenderId: number, limit = 3): Promise<SimilarCase[]> =>
  client.get<SimilarCase[]>(`/analytics/similar-cases/${tenderId}`, { params: { limit } }).then(r => r.data).catch(apiError);

// ─── Ingestion ────────────────────────────────────────────────────────────────
export const uploadFile = (file: File, sheetType?: IngestSheetType): Promise<IngestSummary> => {
  const fd = new FormData();
  fd.append("file", file);
  if (sheetType) fd.append("sheet_type", sheetType);
  return client.post<IngestSummary>("/ingest/csv", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  }).then(r => r.data).catch(apiError);
};

export const uploadCSV = (file: File, sheetType?: IngestSheetType): Promise<IngestSummary> =>
  uploadFile(file, sheetType);

export const uploadExcel = (file: File, sheetType?: IngestSheetType): Promise<IngestSummary> => {
  const fd = new FormData();
  fd.append("file", file);
  if (sheetType) fd.append("sheet_type", sheetType);
  return client.post<IngestSummary>("/ingest/excel", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  }).then(r => r.data).catch(apiError);
};

export const batchScore = (): Promise<{ scored_count: number; message: string }> =>
  client.post<{ scored_count: number; message: string }>("/score/batch").then(r => r.data).catch(apiError);

export const fetchIngestHistory = (_filter?: string): Promise<IngestHistoryItem[]> =>
  client.get<IngestHistoryItem[]>("/ingest/history").then(r => r.data).catch(apiError);

export const fetchIngestStats = (): Promise<IngestStatsResponse> =>
  client.get<IngestStatsResponse>("/ingest/stats").then(r => r.data).catch(apiError);

export const deleteIngestHistory = (id: number | string): Promise<{ ok: boolean; message?: string }> =>
  client.delete<{ ok: boolean; message?: string }>(`/ingest/history/${id}`).then(r => r.data).catch(apiError);

export const clearIngestHistory = (): Promise<{ ok: boolean; message: string }> =>
  client.post<{ ok: boolean; message: string }>("/ingest/clear-history").then(r => r.data).catch(apiError);

// ─── Local explainability helper ──────────────────────────────────────────────
export function buildLocalExplanation(ra: RiskAssessment): ExplanationResult | null {
  const data = ra.explanation_json;
  if (!data) return null;

  const LABELS: Record<string, string> = {
    price_anomaly:          "Price Anomaly",
    repeated_winner:        "Repeated Winner",
    vendor_relation:        "Vendor Relationships",
    bid_rotation:           "Bid Rotation",
    cover_bidding:          "Cover Bidding",
    complementary_bidding:  "Complementary Bidding",
    collusion_emergence:    "Collusion Emergence",
  };

  const factorKeys = Object.keys(data.sub_scores || {
    price_anomaly: 0, repeated_winner: 0, vendor_relation: 0
  });

  const factors = factorKeys.map(fname => {
    const sub = data.sub_scores?.[fname] ?? 0;
    const w = data.weights?.[fname] ?? (1.0 / factorKeys.length);
    const cont = parseFloat((sub * w).toFixed(2));

    let description = `${fname.replace("_", " ").toUpperCase()} sub-score ${sub.toFixed(1)}/100`;
    if (fname === "price_anomaly") {
      description = sub < 5 ? "Bid amounts within normal category range." : `Statistical price anomaly score ${sub.toFixed(1)}/100.`;
    } else if (fname === "repeated_winner") {
      description = sub < 5 ? "No departmental award concentration." : `High win concentration in this department (${sub.toFixed(1)}/100).`;
    } else if (fname === "vendor_relation") {
      description = sub < 5 ? "No shared corporate directors or addresses." : `Detected shared directors or corporate ties between bidders.`;
    } else if (fname === "cover_bidding") {
      description = sub < 5 ? "No token cover bids detected." : `Detected non-competitive bids clustered near winning bid.`;
    } else if (fname === "bid_rotation") {
      description = sub < 5 ? "No cyclical award rotation detected." : `Detected recurring alternating winning syndicate pattern.`;
    } else if (fname === "complementary_bidding") {
      description = sub < 5 ? "Competitive bid dispersion." : `Near-identical clustered bids submitted by competing vendors.`;
    }

    return {
      factor: fname, label: LABELS[fname] ?? fname.replace("_", " ").toUpperCase(),
      sub_score: parseFloat(sub.toFixed(2)),
      weight: parseFloat(w.toFixed(3)),
      contribution: cont, description, is_primary: false,
    };
  });

  factors.sort((a, b) => b.contribution - a.contribution);
  if (factors.length) factors[0].is_primary = true;

  const composite = data.composite_score ?? ra.risk_score ?? 0;
  const cat = (data.risk_category ?? ra.risk_category ?? "low") as RiskCategory;
  const top = factors[0];

  const summary = composite < 26
    ? `This tender scored Low Risk (${composite.toFixed(0)}/100) — no significant anomalies detected.`
    : `This tender was flagged ${cat.toUpperCase()} Risk (score ${composite.toFixed(0)}/100)${
        top ? " primarily driven by " + top.label : ""
      }.`;

  return {
    composite_score: composite,
    risk_category: cat,
    factor_breakdown: factors,
    summary_sentence: summary,
    flagged_factors: factors.filter(f => f.sub_score >= 50).map(f => f.factor),
  };
}
