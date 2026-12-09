import axios, { type AxiosError } from "axios";
import type {
  AuthUser,
  HealthResponse,
  ModelHealthResponse,
  TenderListItem, TenderRead, TenderCreate,
  RiskAssessment, ScoringConfig, RiskCategory,
  IngestSummary, IngestSheetType, ExplanationResult,
  IngestHistoryItem, IngestStatsResponse, IngestPreviewResponse,
  PdfPreviewResponse, QuarantineRecord,
  AnalyticsSummary, TrendsResponse, VendorLeaderboardEntry, SimilarCase,
  VendorSummary, VendorRelationship, VendorBidOut, TenderSimilarity,
  ReviewQueueItem, NoteEntry,
  CollusionNetworkResponse, CollusionExploreResponse, EmergingCartel,
  CounterfactualResponse, WhatIfRecalculation,
  ContagionResponse, SimulationResult,
  AuditLedgerResponse, ModelMetadata,
} from "@/types";

const BASE = (import.meta as unknown as { env: Record<string, string> }).env.VITE_API_URL
  ? `${(import.meta as unknown as { env: Record<string, string> }).env.VITE_API_URL}/api/v1`
  : "/api/v1";

const client = axios.create({
  baseURL: BASE,
  headers: { "Content-Type": "application/json" },
  withCredentials: true,
  timeout: 60_000,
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

client.interceptors.response.use(
  (res) => res,
  (err: AxiosError) => {
    if (err.response?.status === 401 && !err.config?.url?.includes("/auth/login")) {
      localStorage.removeItem("tg_auth_user");
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject(err);
  },
);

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
  session_id?: string | null;
  user: {
    id: string;
    name: string;
    email: string;
    role: "admin" | "auditor";
  };
}

export interface SessionInfo {
  session_id: string;
  ip_address?: string | null;
  user_agent?: string | null;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  is_current: boolean;
}

export const loginApi = (email: string, password: string): Promise<LoginResponseData> =>
  client.post<LoginResponseData>("/auth/login", { email, password }).then(r => r.data).catch(apiError);

export const logoutApi = (): Promise<{ ok: boolean; message: string }> =>
  client.post("/auth/logout").then(r => r.data).catch(apiError);

export const fetchMeApi = (): Promise<AuthUser> =>
  client.get<AuthUser>("/auth/me").then(r => r.data).catch(apiError);

export const fetchSessionsApi = (): Promise<SessionInfo[]> =>
  client.get<SessionInfo[]>("/auth/sessions").then(r => r.data).catch(apiError);

export const revokeSessionApi = (sessionId: string): Promise<{ ok: boolean; session_id: string }> =>
  client.delete(`/auth/sessions/${encodeURIComponent(sessionId)}`).then(r => r.data).catch(apiError);

export const logoutAllApi = (): Promise<{ ok: boolean; revoked_count: number }> =>
  client.post("/auth/logout-all").then(r => r.data).catch(apiError);

export const changePasswordApi = (current_password: string, new_password: string): Promise<{ ok: boolean; message: string }> =>
  client.post("/auth/change-password", { current_password, new_password }).then(r => r.data).catch(apiError);

// ─── Health ───────────────────────────────────────────────────────────────────
export const fetchHealth      = () => client.get<HealthResponse>("/health").then(r => r.data).catch(apiError);
export const fetchDbHealth    = () => client.get<HealthResponse>("/health/db").then(r => r.data).catch(apiError);
export const fetchModelHealth = () => client.get<ModelHealthResponse>("/health/models").then(r => r.data).catch(apiError);

// ─── Tenders ──────────────────────────────────────────────────────────────────
export const fetchTenders = (skip = 0, limit = 200, category?: string): Promise<TenderListItem[]> =>
  client.get<TenderListItem[]>("/tenders", {
    params: {
      skip,
      limit: Math.min(Math.max(limit, 1), 200),
      ...(category && category !== "all" ? { category } : {}),
    },
  }).then(r => r.data).catch(apiError);

export const fetchTender = (id: number): Promise<TenderRead> =>
  client.get<TenderRead>(`/tenders/${id}`).then(r => r.data).catch(apiError);

export const createTender = (p: TenderCreate): Promise<TenderRead> =>
  client.post<TenderRead>("/tenders", p).then(r => r.data).catch(apiError);

// ─── Vendors ──────────────────────────────────────────────────────────────────
export const fetchVendors = (skip = 0, limit = 200): Promise<VendorSummary[]> =>
  client.get<VendorSummary[]>("/vendors", { params: { skip, limit: Math.min(Math.max(limit, 1), 200) } }).then(r => r.data).catch(apiError);

export const fetchVendor = (id: number): Promise<VendorSummary> =>
  client.get<VendorSummary>(`/vendors/${id}`).then(r => r.data).catch(apiError);

export const fetchVendorRelationships = (id: number): Promise<VendorRelationship[]> =>
  client.get<VendorRelationship[]>(`/vendors/${id}/relationships`).then(r => r.data).catch(apiError);

export const fetchVendorBids = (id: number): Promise<VendorBidOut[]> =>
  client.get<VendorBidOut[]>(`/vendors/${id}/bids`).then(r => r.data).catch(apiError);

export const fetchVendorTenderSimilarity = (
  id: number, 
  minSimilarity = 0.6, 
  limit = 20
): Promise<TenderSimilarity[]> =>
  client.get<TenderSimilarity[]>(`/vendors/${id}/tender-similarity`, {
    params: { min_similarity: minSimilarity, limit }
  }).then(r => r.data).catch(apiError);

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
  adjustments: Record<string, unknown>,
): Promise<WhatIfRecalculation> =>
  client.post<WhatIfRecalculation>("/score/what-if", { base_scores: baseScores, adjustments }).then(r => r.data).catch(apiError);

export const fetchModelMetadata = (): Promise<ModelMetadata> =>
  client.get<ModelMetadata>("/score/model-metadata").then(r => r.data).catch(apiError);

export const fetchScenarioValidation = (refresh = false): Promise<any> =>
  client.get("/score/scenario-validation", { params: refresh ? { refresh: true } : {} }).then(r => r.data).catch(apiError);

export const fetchEvaluationLab = (refresh = false): Promise<any> =>
  client.get("/score/evaluation-lab", { params: refresh ? { refresh: true } : {} }).then(r => r.data).catch(apiError);

export const compareTendersApi = (tenderIds: number[]): Promise<any> =>
  client.get("/tenders/compare", { params: { tender_ids: tenderIds.join(",") } }).then(r => r.data).catch(apiError);

export const fetchTenderBoqAnalysis = (tenderId: number): Promise<any> =>
  client.get(`/tenders/${tenderId}/boq-analysis`).then(r => r.data).catch(apiError);

export const fetchTenderLifecycle = (tenderId: number): Promise<any> =>
  client.get(`/tenders/${tenderId}/lifecycle`).then(r => r.data).catch(apiError);

export const fetchTenderEvidenceTimeline = (tenderId: number): Promise<{ tender_id: number; total_events: number; events: any[] }> =>
  client.get(`/tenders/${tenderId}/evidence-timeline`).then(r => r.data).catch(apiError);


export const updateTenderLifecycle = (tenderId: number, payload: Record<string, unknown>): Promise<any> =>
  client.patch(`/tenders/${tenderId}/lifecycle`, payload).then(r => r.data).catch(apiError);

export const askInvestigationAssistant = (tenderId: number, question: string): Promise<any> =>
  client.post(`/tenders/${tenderId}/assistant`, { question }).then(r => r.data).catch(apiError);

export const fetchRiskHeatmap = (months = 6, filters?: { category?: string; status?: string }): Promise<any> =>
  client.get("/analytics/risk-heatmap", {
    params: {
      months,
      ...(filters?.category && filters.category !== "all" ? { category: filters.category } : {}),
      ...(filters?.status && filters.status !== "all" ? { status: filters.status } : {}),
    },
  }).then(r => r.data).catch(apiError);

export const fetchCollusionTimeline = (params?: { department?: string; start_date?: string; end_date?: string; vendor_ids?: string }): Promise<any> =>
  client.get("/collusion/timeline", { params }).then(r => r.data).catch(apiError);

// ─── Collusion Network & Graph Exploration ────────────────────────────────────
export const fetchCollusionGraph = (
  department?: string,
  minCoBids = 1,
  timeDecay = true,
): Promise<CollusionNetworkResponse> =>
  client.get<CollusionNetworkResponse>("/collusion/graph", {
    params: { department: department || undefined, min_co_bids: minCoBids, time_decay: timeDecay },
  }).then(r => r.data).catch(apiError);

export const fetchEmergingCartels = (): Promise<EmergingCartel[]> =>
  client.get<EmergingCartel[]>("/collusion/emerging-cartels").then(r => r.data).catch(apiError);

export const exploreCollusionSubgraph = (
  startVendorId: number,
  mode: "bfs" | "dfs" = "bfs",
  maxDepth = 3,
  department?: string,
): Promise<CollusionExploreResponse> =>
  client.get<CollusionExploreResponse>("/collusion/explore", {
    params: { start_vendor_id: startVendorId, mode, max_depth: maxDepth, department: department || undefined },
  }).then(r => r.data).catch(apiError);

// ─── Cross-Department Risk Contagion ──────────────────────────────────────────
export const fetchDepartmentContagion = (): Promise<ContagionResponse> =>
  client.get<ContagionResponse>("/propagation/contagion").then(r => r.data).catch(apiError);

// ─── Bid-Rigging Simulator ────────────────────────────────────────────────────
export const runBidRiggingSimulation = (params: {
  scheme: string;
  num_vendors: number;
  num_tenders: number;
  noise_level: number;
  department: string;
}): Promise<SimulationResult> =>
  client.post<SimulationResult>("/simulator/run", params).then(r => r.data).catch(apiError);

// ─── Tamper-Evident Audit Ledger ──────────────────────────────────────────────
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

export const fetchComparativeReport = (tenderIds: number[]): Promise<any> =>
  client.get("/reports/comparative", { params: { tender_ids: tenderIds.join(",") } }).then(r => r.data).catch(apiError);

// ─── Investigation Queue & Case Workflow ──────────────────────────────────────
export const fetchReviewQueue = (limit = 200, minRisk = 0, status?: string): Promise<ReviewQueueItem[]> =>
  client.get<ReviewQueueItem[]>("/review/queue", {
    params: { limit, min_risk: minRisk, ...(status && status !== "ALL" ? { status } : {}) },
  }).then(r => r.data).catch(apiError);

export const updateTenderReviewStatus = (
  tenderId: number,
  status: string,
  caseNotes: string,
  extra?: {
    priority?: "critical" | "high" | "medium" | "low";
    assigned_to?: string;
    evidence_links?: string[];
    decision_rationale?: string;
  },
): Promise<{ tender_id: number; review_status: string }> =>
  client.patch(`/tenders/${tenderId}/review`, {
    review_status: status,
    case_notes: caseNotes,
    priority: extra?.priority,
    assigned_to: extra?.assigned_to,
    evidence_links: extra?.evidence_links,
    decision_rationale: extra?.decision_rationale,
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
    params: { department: department || undefined },
  }).then(r => r.data).catch(apiError);

export const fetchSimilarCases = (tenderId: number, limit = 3): Promise<SimilarCase[]> =>
  client.get<SimilarCase[]>(`/analytics/similar-cases/${tenderId}`, { params: { limit } }).then(r => r.data).catch(apiError);

export const fetchMarketConcentration = (): Promise<any[]> =>
  client.get("/analytics/market-concentration").then(r => r.data).catch(apiError);

export const fetchTenderDocumentSimilarity = (tenderId: number): Promise<any> =>
  client.get(`/tenders/${tenderId}/document-similarity`).then(r => r.data).catch(apiError);

// ─── Data Import Centre & Quarantine ──────────────────────────────────────────
export const previewUpload = (file: File, sheet: IngestSheetType = "tenders"): Promise<IngestPreviewResponse> => {
  const fd = new FormData();
  fd.append("file", file);
  return client.post<IngestPreviewResponse>("/ingest/preview", fd, {
    params: { sheet },
    headers: { "Content-Type": "multipart/form-data" },
  }).then(r => r.data).catch(apiError);
};

export const uploadFile = (
  file: File,
  sheetType: IngestSheetType = "tenders",
  options?: { provenance?: string; columnMapping?: Record<string, string>; idempotentSkip?: boolean },
): Promise<IngestSummary> => {
  const fd = new FormData();
  fd.append("file", file);
  if (options?.columnMapping && Object.keys(options.columnMapping).length > 0) {
    fd.append("column_mapping", JSON.stringify(options.columnMapping));
  }
  return client.post<IngestSummary>("/ingest/csv", fd, {
    params: {
      sheet: sheetType === "auto" ? "tenders" : sheetType,
      provenance: options?.provenance || "user_upload",
      idempotent_skip: options?.idempotentSkip ?? true,
    },
    headers: { "Content-Type": "multipart/form-data" },
  }).then(r => r.data).catch(apiError);
};

export const uploadCSV = uploadFile;

export const uploadExcel = (
  file: File,
  sheetType: IngestSheetType = "tenders",
  options?: { provenance?: string; columnMapping?: Record<string, string>; idempotentSkip?: boolean },
): Promise<IngestSummary> => {
  const fd = new FormData();
  fd.append("file", file);
  if (options?.columnMapping && Object.keys(options.columnMapping).length > 0) {
    fd.append("column_mapping", JSON.stringify(options.columnMapping));
  }
  return client.post<IngestSummary>("/ingest/excel", fd, {
    params: {
      sheet: sheetType === "auto" ? "tenders" : sheetType,
      provenance: options?.provenance || "user_upload",
      idempotent_skip: options?.idempotentSkip ?? true,
    },
    headers: { "Content-Type": "multipart/form-data" },
  }).then(r => r.data).catch(apiError);
};

export const previewPdf = (file: File): Promise<PdfPreviewResponse> => {
  const fd = new FormData();
  fd.append("file", file);
  return client.post<PdfPreviewResponse>("/ingest/pdf/preview", fd, {
    headers: { "Content-Type": "multipart/form-data" },
  }).then(r => r.data).catch(apiError);
};

export const confirmPdfIngest = (
  file: File,
  fields: {
    title: string;
    department?: string;
    estimated_value?: number;
    currency?: string;
    published_date?: string;
    deadline?: string;
    category?: string;
    provenance?: string;
  },
): Promise<TenderRead> => {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("title", fields.title);
  if (fields.department) fd.append("department", fields.department);
  if (fields.estimated_value !== undefined) fd.append("estimated_value", String(fields.estimated_value));
  fd.append("currency", fields.currency || "USD");
  if (fields.published_date) fd.append("published_date", fields.published_date);
  if (fields.deadline) fd.append("deadline", fields.deadline);
  if (fields.category) fd.append("category", fields.category);
  fd.append("provenance", fields.provenance || "user_upload");
  fd.append("confirmed", "true");
  return client.post<TenderRead>("/ingest/pdf", fd, {
    headers: { "Content-Type": "multipart/form-data" },
  }).then(r => r.data).catch(apiError);
};

export const batchScore = (tenderIds?: number[], rescore = false): Promise<{ scored: number; skipped: number; results: RiskAssessment[] }> =>
  client.post<{ scored: number; skipped: number; results: RiskAssessment[] }>("/score/batch", {
    tender_ids: tenderIds,
    rescore,
  }).then(r => r.data).catch(apiError);

export const fetchIngestHistory = (filter?: string): Promise<IngestHistoryItem[]> =>
  client.get<IngestHistoryItem[]>("/ingest/history", {
    params: filter && filter !== "all" ? { sheet: filter } : undefined,
  }).then(r => r.data).catch(apiError);

export const fetchIngestStats = (): Promise<IngestStatsResponse> =>
  client.get<IngestStatsResponse>("/ingest/stats").then(r => r.data).catch(apiError);

export const rollbackIngestJob = (batchId: string): Promise<{ ok: boolean; deleted: Record<string, number> }> =>
  client.post(`/ingest/jobs/${batchId}/rollback`).then(r => r.data).catch(apiError);

export const deleteIngestHistory = (id: number | string): Promise<{ ok: boolean; message?: string }> =>
  client.delete<{ ok: boolean; message?: string }>(`/ingest/history/${id}`).then(r => r.data).catch(apiError);

export const clearIngestHistory = (): Promise<{ ok: boolean; message: string }> =>
  client.post<{ ok: boolean; message: string }>("/ingest/clear-history").then(r => r.data).catch(apiError);

export const downloadTemplate = async (sheetType: string, format: "csv" | "xlsx" = "csv") => {
  const resp = await client.get(`/ingest/templates/${sheetType}`, { params: { format }, responseType: "blob" });
  const ext = sheetType === "multi_sheet" || format === "xlsx" ? "xlsx" : "csv";
  const fname = sheetType === "multi_sheet" ? "TenderGuard_Procurement_Template.xlsx" : `tenderguard_${sheetType}_template.${ext}`;
  const url = window.URL.createObjectURL(new Blob([resp.data]));
  const a = document.createElement("a");
  a.href = url;
  a.download = fname;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(url);
};

export const fetchDemoFiles = (): Promise<{ files: Array<{ filename: string; size_bytes: number; kind: string; download_url: string }> }> =>
  client.get("/ingest/demo-files").then(r => r.data).catch(apiError);

export const downloadDemoFile = async (filename: string) => {
  const resp = await client.get(`/ingest/demo-files/${encodeURIComponent(filename)}`, { responseType: "blob" });
  const url = window.URL.createObjectURL(new Blob([resp.data]));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(url);
};

export const fetchQuarantineRecords = (status = "pending"): Promise<QuarantineRecord[]> =>
  client.get<QuarantineRecord[]>("/quarantine", { params: status === "all" ? {} : { status } }).then(r => r.data).catch(apiError);

export const exportQuarantineCsv = async (status = "pending") => {
  const resp = await client.get("/quarantine/export", { params: { status }, responseType: "blob" });
  const url = window.URL.createObjectURL(new Blob([resp.data], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "tenderguard_quarantine_report.csv";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(url);
};

export const resolveQuarantineRecord = (id: number, correctedData: Record<string, any>): Promise<QuarantineRecord> =>
  client.post<QuarantineRecord>(`/quarantine/${id}/resolve`, { corrected_data: correctedData }).then(r => r.data).catch(apiError);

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
    price_anomaly: 0, repeated_winner: 0, vendor_relation: 0,
  });

  const factors = factorKeys.map(fname => {
    const sub = data.sub_scores?.[fname] ?? 0;
    const w = data.weights?.[fname] ?? (1.0 / factorKeys.length);
    const cont = parseFloat((sub * w).toFixed(2));

    let description = `${fname.replace(/_/g, " ").toUpperCase()} indicator score ${sub.toFixed(1)}/100`;
    if (fname === "price_anomaly") {
      description = sub < 5 ? "Bid amounts within normal category range." : `Statistical price anomaly score ${sub.toFixed(1)}/100.`;
    } else if (fname === "repeated_winner") {
      description = sub < 5 ? "No departmental award concentration." : `High win concentration in this department (${sub.toFixed(1)}/100).`;
    } else if (fname === "vendor_relation") {
      description = sub < 5 ? "No shared corporate directors or addresses." : `Detected shared directors or corporate ties between bidders.`;
    } else if (fname === "cover_bidding") {
      description = sub < 5 ? "No token cover bids detected." : `Detected non-competitive bids clustered near winning bid.`;
    } else if (fname === "bid_rotation") {
      description = sub < 5 ? "No cyclical award rotation detected." : `Detected recurring alternating winning pattern.`;
    } else if (fname === "complementary_bidding") {
      description = sub < 5 ? "Competitive bid dispersion." : `Near-identical clustered bids submitted by competing vendors.`;
    } else if (fname === "collusion_emergence") {
      description = sub < 5 ? "No accelerating co-bidding trend." : `Accelerating co-bidding frequency detected (${sub.toFixed(1)}/100).`;
    }

    return {
      factor: fname,
      label: LABELS[fname] ?? fname.replace(/_/g, " ").toUpperCase(),
      sub_score: parseFloat(sub.toFixed(2)),
      weight: parseFloat(w.toFixed(3)),
      contribution: cont,
      description,
      is_primary: false,
    };
  });

  factors.sort((a, b) => b.contribution - a.contribution);
  if (factors.length) factors[0].is_primary = true;

  const composite = data.composite_score ?? ra.risk_score ?? 0;
  const cat = (data.risk_category ?? ra.risk_category ?? "low") as RiskCategory;

  const summary = composite < 10
    ? `Low statistical risk (${composite.toFixed(0)}/100) — no significant anomalies detected.`
    : `Flagged ${cat.toUpperCase()} risk (${composite.toFixed(0)}/100) primarily driven by ${factors[0]?.label ?? "multiple indicators"}; human review recommended.`;

  return {
    composite_score: composite,
    risk_category: cat,
    factor_breakdown: factors,
    summary_sentence: summary,
    flagged_factors: factors.filter(f => f.sub_score >= 50).map(f => f.factor),
  };
}
