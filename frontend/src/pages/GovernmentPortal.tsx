import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  FileText, ShieldAlert, Sparkles, CheckCircle2, AlertOctagon,
  Unlock, Key, Search, Send, FileCode, Check, RefreshCw, AlertTriangle
} from "lucide-react";
import toast from "react-hot-toast";
import { scanTenderSpecification, executeBidOpeningCeremony } from "@/services/api";
import type { SpecScanResult } from "@/types";
import ErrorBanner from "@/components/ErrorBanner";
import ExaminerDemoBanner, { type DemoScript } from "@/components/ExaminerDemoBanner";

const PRESET_SPECIFICATIONS = [
  {
    id: "it_biased",
    name: "1. IT Backbone (Heavy Bias: Cisco-only lock & $80M turnover)",
    title: "Supply and Commissioning of Enterprise Core Backbone Routing Infrastructure",
    description: "All equipment must strictly be Cisco Catalyst 9500 series or exact proprietary Cisco ASIC equivalent. Bidders must be exclusive sole authorized Tier-1 Gold OEM certified partners. Minimum annual turnover of $80 million required in the preceding financial year. Vendor must maintain a registered local office within municipal limits.",
  },
  {
    id: "medical_biased",
    name: "2. Healthcare (Extreme Bias: GE/Siemens proprietary RF coil & brand lockout)",
    title: "Procurement of 3T Superconducting MRI Diagnostic Imaging Suite",
    description: "The MRI scanner must strictly feature proprietary GE Healthcare Signa Premier RF coil technology or Siemens Tim+Dot architecture. Only bidders with prior state health supplier certifications for the exact brand will be entertained. Foreign equivalent vendors without existing local assembly centers are barred.",
  },
  {
    id: "roads_biased",
    name: "3. Roads & Civil Works (Biased: Proprietary German asphalt plant radius)",
    title: "Construction of Expressway Section 4 Bituminous Concrete Surface",
    description: "Contractor must own an operational Wirtgen or Ammann 240 TPH asphalt mixing plant located within a 15-kilometer radius of the project site. Subcontracting of blacktop surfacing is completely barred. Minimum 10 years continuous municipal asphalt experience required.",
  },
  {
    id: "solar_open",
    name: "4. Clean Energy (Open & Fair: International IEC & MNRE standards)",
    title: "Turnkey Installation of 500kW Grid-Tied Solar Photovoltaic Rooftop Array",
    description: "Design, supply, and installation of crystalline silicon solar PV modules compliant with IEC 61215 and IEC 61730 international standards. Inverters must adhere to IEEE 1547 interconnection guidelines. Open to all qualified electrical contractors possessing valid MNRE channel partner registration.",
  },
  {
    id: "network_open",
    name: "5. Campus Network (Open & Fair: IEEE 802.3bz & OSPF standard protocols)",
    title: "Open Tender for Campus High-Speed Networking and Layer 3 Routing Switches",
    description: "Supply of commercial enterprise-grade managed Ethernet switches supporting IEEE 802.3bz standards, open standard BGP/OSPF routing protocols, and open SNMP v3 telemetry. Open to all registered communications hardware providers meeting standard warranty specifications.",
  },
];

export default function GovernmentPortal() {
  const [activeTab, setActiveTab] = useState<"scanner" | "opening">("scanner");
  const [selectedPresetId, setSelectedPresetId] = useState<string>("it_biased");

  // Scanner state
  const [title, setTitle] = useState(PRESET_SPECIFICATIONS[0].title);
  const [description, setDescription] = useState(PRESET_SPECIFICATIONS[0].description);
  const [scanning, setScanning] = useState(false);
  const [scanResult, setScanResult] = useState<SpecScanResult | null>(null);

  const applySpecPreset = (presetId: string) => {
    setSelectedPresetId(presetId);
    const found = PRESET_SPECIFICATIONS.find(p => p.id === presetId);
    if (found) {
      setTitle(found.title);
      setDescription(found.description);
    }
  };

  // Bid opening state
  const [tenderIdInput, setTenderIdInput] = useState<number>(1);
  const [commissionerName, setCommissionerName] = useState("Chief Evaluation Commissioner");
  const [unsealing, setUnsealing] = useState(false);
  const [openingResult, setOpeningResult] = useState<any>(null);

  const handleScan = async () => {
    if (!title.trim() || !description.trim()) {
      toast.error("Please provide both tender title and specification text.");
      return;
    }
    try {
      setScanning(true);
      const res = await scanTenderSpecification(title, description);
      setScanResult(res);
      if (res.is_biased) {
        toast.error("Anti-competitive clauses detected in tender specifications!");
      } else {
        toast.success("Specification complies with open competition standards.");
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Scanning failed");
    } finally {
      setScanning(false);
    }
  };

  const handleOpenBids = async () => {
    try {
      setUnsealing(true);
      const res = await executeBidOpeningCeremony(tenderIdInput, commissionerName);
      setOpeningResult(res);
      toast.success(`Ceremony Completed: ${res.unsealed_bids_count} sealed envelopes unsealed.`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Bid opening ceremony failed.");
    } finally {
      setUnsealing(false);
    }
  };

  const AUTHORITY_DEMO_SCRIPT: DemoScript = {
    pageTitle: "AI Tender Specification Restrictiveness Scanner",
    badge: "NLP Anti-Locking Engine",
    whatIsDone: "We fed a tender specification drafted by a procurement officer into our NLP Scanner. The AI instantly detected 3 proprietary restrictive traps: mandatory brand locking ('Cisco Catalyst'), exorbitant turnover qualification ($80M), and sole-partner OEM restrictions.",
    whyDone: "Corrupt officials rig tenders before bids are even submitted. They draft technical specifications tailored to exactly ONE favored vendor (e.g. requiring a specific brand or impossible qualification) so all other bidders are disqualified.",
    useAndImpact: "Catches procurement bias at the drafting stage before publication, preventing biased tenders from ever reaching the market.",
    examinerScript: "Respected examiners, corruption doesn't just happen during bidding; it begins during specification drafting. Corrupt authorities often draft 'tailor-made' clauses designed to exclude fair competitors. Our NLP Specification Scanner analyzes tender drafts using rule-based and semantic NLP. When tested on this sample notice, the scanner flags brand-locking, exorbitant turnover thresholds, and geographical discrimination clauses in under 1 second, recommending statutory open-standard language.",
  };

  const handleRunDemo = async () => {
    setActiveTab("scanner");
    setSelectedPresetId(PRESET_SPECIFICATIONS[0].id);
    setTitle(PRESET_SPECIFICATIONS[0].title);
    setDescription(PRESET_SPECIFICATIONS[0].description);
    try {
      setScanning(true);
      const res = await scanTenderSpecification(PRESET_SPECIFICATIONS[0].title, PRESET_SPECIFICATIONS[0].description);
      setScanResult(res);
      toast.success("NLP Specification Scan Complete.");
    } catch (e) {
      toast.error("Scan failed.");
    } finally {
      setScanning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1-Click Examiner Demo Banner */}
      <ExaminerDemoBanner
        script={AUTHORITY_DEMO_SCRIPT}
        onRunDemo={handleRunDemo}
        isRunning={scanning}
      />

      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Procurement Authority Operations
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-500 border border-amber-500/20 flex items-center gap-1">
              <Sparkles size={12} /> Real-Time Specification Audit
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white mt-1">
            Procurement Authority &amp; Integrity Portal
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
            NLP specification restrictiveness scanner to prevent vendor lock-in, and dual-key cryptographic bid opening ceremony.
          </p>
        </div>

        {/* Tab Pills */}
        <div className="flex bg-surface-200 dark:bg-navy-800 p-1 rounded-xl text-xs font-semibold">
          <button
            onClick={() => setActiveTab("scanner")}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              activeTab === "scanner"
                ? "bg-white dark:bg-navy-950 text-indigo-600 dark:text-indigo-400 shadow-sm"
                : "text-surface-600 dark:text-navy-300 hover:text-surface-900"
            }`}
          >
            NLP Spec Scanner
          </button>
          <button
            onClick={() => setActiveTab("opening")}
            className={`px-3 py-1.5 rounded-lg transition-colors ${
              activeTab === "opening"
                ? "bg-white dark:bg-navy-950 text-indigo-600 dark:text-indigo-400 shadow-sm"
                : "text-surface-600 dark:text-navy-300 hover:text-surface-900"
            }`}
          >
            Dual-Key Bid Opening
          </button>
        </div>
      </div>

      {activeTab === "scanner" ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Scanner Input Panel */}
          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800 gap-2">
              <div className="flex items-center gap-2">
                <FileText size={16} className="text-indigo-500" />
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Tender Specification Drafter
                </h3>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span className="font-semibold text-surface-500 dark:text-navy-400">Load Preset Draft:</span>
                <select
                  value={selectedPresetId}
                  onChange={e => applySpecPreset(e.target.value)}
                  className="px-2.5 py-1 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold max-w-xs"
                >
                  {PRESET_SPECIFICATIONS.map(p => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="space-y-3">
              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  Procurement Title
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={e => setTitle(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  Technical Specifications &amp; Eligibility Clauses
                </label>
                <textarea
                  rows={8}
                  value={description}
                  onChange={e => setDescription(e.target.value)}
                  placeholder="Paste tender specifications, equipment requirements, OEM clauses, and turnover eligibility terms..."
                  className="w-full p-3 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500 resize-none font-sans"
                />
              </div>

              <button
                type="button"
                onClick={handleScan}
                disabled={scanning}
                className="w-full py-2.5 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white transition-all shadow-md flex items-center justify-center gap-2"
              >
                {scanning ? <RefreshCw size={14} className="animate-spin" /> : <Search size={14} />}
                Scan Specification with Anti-Bias NLP Engine
              </button>
            </div>
          </div>

          {/* Scanner Analysis Output */}
          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800">
              <div className="flex items-center gap-2">
                <Sparkles size={16} className="text-indigo-500" />
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Restrictiveness &amp; Lock-in Analysis
                </h3>
              </div>
              {scanResult && (
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-black tracking-wide ${
                    scanResult.compliance_rating === "REJECTED_BIASED"
                      ? "bg-red-500 text-white"
                      : scanResult.compliance_rating === "WARNING_RESTRICTIVE"
                      ? "bg-amber-500 text-white"
                      : "bg-emerald-500 text-white"
                  }`}
                >
                  {scanResult.compliance_rating}
                </span>
              )}
            </div>

            {scanResult ? (
              <div className="space-y-4">
                <div className="flex items-center gap-4 p-4 rounded-xl bg-surface-200/50 dark:bg-navy-950/60 border border-surface-200 dark:border-navy-800">
                  <div className="text-center">
                    <span className="text-2xl font-black font-mono text-red-500">
                      {scanResult.restrictiveness_score}
                    </span>
                    <span className="text-[10px] text-surface-400 dark:text-navy-500 block uppercase font-bold">
                      Bias Index / 100
                    </span>
                  </div>
                  <div className="h-8 w-px bg-surface-300 dark:bg-navy-700" />
                  <p className="text-xs text-surface-700 dark:text-navy-300 font-medium leading-snug">
                    {scanResult.recommendation}
                  </p>
                </div>

                {/* Detected Flags */}
                <div className="space-y-2">
                  <span className="text-xs font-bold text-surface-800 dark:text-navy-200 block">
                    Detected Anti-Competitive Clauses ({scanResult.flags_detected.length})
                  </span>

                  {scanResult.flags_detected.length > 0 ? (
                    scanResult.flags_detected.map((flag: any, idx: number) => (
                      <div
                        key={idx}
                        className="p-3 rounded-xl bg-red-500/5 dark:bg-red-950/20 border border-red-500/20 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-red-600 dark:text-red-400">
                            {flag.rule}
                          </span>
                          <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-red-500/20 text-red-500">
                            +{flag.penalty} Penalty Pts
                          </span>
                        </div>
                        <p className="text-[11px] text-surface-600 dark:text-navy-300">
                          <b>Remedy:</b> {flag.remedy}
                        </p>
                      </div>
                    ))
                  ) : (
                    <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
                      <CheckCircle2 size={16} />
                      Zero proprietary brand locks or discriminatory qualification clauses detected.
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="py-16 text-center text-xs text-surface-400 dark:text-navy-500">
                Click <b>Scan Specification</b> to evaluate tender terms against anti-corruption competition standards.
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Bid Opening Ceremony Panel */
        <div className="max-w-2xl mx-auto bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-6 shadow-card space-y-5">
          <div className="flex items-center gap-2 pb-3 border-b border-surface-200 dark:border-navy-800">
            <Key size={18} className="text-indigo-500" />
            <div>
              <h3 className="text-base font-bold text-surface-900 dark:text-white">
                Dual-Key Cryptographic Bid Opening Ceremony
              </h3>
              <p className="text-xs text-surface-500 dark:text-navy-400">
                Statutory dual-envelope unsealing protocol with instant AI collusion scoring trigger.
              </p>
            </div>
          </div>

          <div className="space-y-4">
            <div>
              <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                Select Procurement Tender to Unseal:
              </label>
              <select
                value={tenderIdInput}
                onChange={e => setTenderIdInput(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
              >
                <option value={458}>Tender #458: Transform Seamless Action-Items (Baldwin Ltd Bidder)</option>
                <option value={443}>Tender #443: Syndicate Holistic Initiatives (Ministry of Finance)</option>
                <option value={501}>Tender #501: Construction of Bridge over Nag River (Roads Authority)</option>
                <option value={101}>Tender #101: Streamline Robust Architectures (National Roads Authority)</option>
                <option value={70}>Tender #70: Grow Ubiquitous Paradigms (Department of Defence)</option>
                <option value={1}>Tender #1: Core Administrative Infrastructure System</option>
              </select>
            </div>

            <div>
              <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                Presiding Evaluation Officer / Commissioner
              </label>
              <input
                type="text"
                value={commissionerName}
                onChange={e => setCommissionerName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white"
              />
            </div>

            <button
              onClick={handleOpenBids}
              disabled={unsealing}
              className="w-full py-3 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white shadow-md flex items-center justify-center gap-2 transition-all hover:scale-[1.01]"
            >
              {unsealing ? (
                <>
                  <RefreshCw size={14} className="animate-spin" />
                  Unsealing Cryptographic Escrow &amp; Scoring Bids...
                </>
              ) : (
                <>
                  <Unlock size={15} />
                  Authorize Dual-Key Bid Unsealing &amp; Trigger AI Audit
                </>
              )}
            </button>

            {openingResult && (
              <div className="mt-4 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs space-y-2">
                <div className="flex items-center gap-2 font-bold text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 size={16} />
                  Unsealing Ceremony Completed Successfully
                </div>
                <div className="text-[11px] text-surface-700 dark:text-navy-200 space-y-1 font-mono">
                  <div>Tender ID: #{openingResult.tender_id}</div>
                  <div>Envelopes Opened: {openingResult.unsealed_bids_count} bids</div>
                  <div>Post-Opening Risk Score: <b className="text-red-500">{openingResult.post_opening_risk_score.toFixed(1)}/100 ({openingResult.post_opening_risk_category.toUpperCase()})</b></div>
                  <div>Timestamp: {openingResult.opened_at}</div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
