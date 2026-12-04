import { useState } from "react";
import {
  Lock, CheckCircle2, ShieldCheck, DollarSign, UserCheck, Sparkles
} from "lucide-react";
import toast from "react-hot-toast";
import { submitSealedBid } from "@/services/api";
import ExaminerDemoBanner, { type DemoScript } from "@/components/ExaminerDemoBanner";

const PRESET_TENDERS = [
  { id: 458, title: "Tender #458: Transform Seamless Action-Items ($5,386,155 Est)", budget: 5386155, dept: "National Roads Authority" },
  { id: 443, title: "Tender #443: Syndicate Holistic Initiatives ($8,258,209 Est)", budget: 8258209, dept: "Ministry of Finance" },
  { id: 501, title: "Tender #501: Construction of Bridge over Nag River ($3,867,825 Est)", budget: 3867825, dept: "National Roads Authority" },
  { id: 101, title: "Tender #101: Streamline Robust Architectures ($24,487,120 Est)", budget: 24487120, dept: "Department of Information Technology" },
  { id: 70, title: "Tender #70: Grow Ubiquitous Paradigms ($24,546,158 Est)", budget: 24546158, dept: "Department of Defence" },
];

const PRESET_VENDORS = [
  { id: 1, name: "Vendor #1: Baldwin Ltd (REG-LR8637ZA)", signer: "Allison Hill, Director" },
  { id: 2, name: "Vendor #2: Ortiz-Mack (REG-OM9128BC)", signer: "Marcus Ortiz, Principal Partner" },
  { id: 3, name: "Vendor #3: Apex Infra Corp (REG-AI4512DE)", signer: "David Chen, Chief Engineer" },
  { id: 4, name: "Vendor #4: CyberTech Global (REG-CG7789FG)", signer: "Sarah Jenkins, VP Government Solutions" },
  { id: 5, name: "Vendor #5: Smith PLC (REG-SP3321KL)", signer: "Robert Smith, Managing Director" },
];

export default function VendorPortal() {
  const [selectedDept, setSelectedDept] = useState<string>("all");
  const [tenderId, setTenderId] = useState<number>(458);
  const [vendorId, setVendorId] = useState<number>(1);
  const [financialAmount, setFinancialAmount] = useState<number>(4850000);
  const [technicalProposal, setTechnicalProposal] = useState(
    "Technical submission complying with statutory engineering standards, ISO 9001 quality assurance, and milestone completion schedule."
  );
  const [authorizedSigner, setAuthorizedSigner] = useState("Allison Hill, Director");
  const [submitting, setSubmitting] = useState(false);
  const [receipt, setReceipt] = useState<any>(null);

  const availableTenders = selectedDept === "all"
    ? PRESET_TENDERS
    : PRESET_TENDERS.filter(t => t.dept === selectedDept);

  const applyBidStrategy = (strategy: string) => {
    const active = PRESET_TENDERS.find(t => t.id === tenderId) || PRESET_TENDERS[0];
    if (strategy === "competitive") {
      setFinancialAmount(Math.round(active.budget * 0.90));
    } else if (strategy === "benchmark") {
      setFinancialAmount(Math.round(active.budget * 0.98));
    } else if (strategy === "cover") {
      setFinancialAmount(Math.round(active.budget * 1.15));
    }
  };

  const handleTenderSelect = (tid: number) => {
    setTenderId(tid);
    const t = PRESET_TENDERS.find(x => x.id === tid);
    if (t) setFinancialAmount(Math.round(t.budget * 0.95));
  };

  const handleVendorSelect = (vid: number) => {
    setVendorId(vid);
    const v = PRESET_VENDORS.find(x => x.id === vid);
    if (v) setAuthorizedSigner(v.signer);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      const res = await submitSealedBid({
        tender_id: tenderId,
        vendor_id: vendorId,
        technical_proposal: technicalProposal,
        financial_bid_amount: financialAmount,
        authorized_signer: authorizedSigner,
      });
      setReceipt(res);
      toast.success("Sealed Bid Committed into Cryptographic Escrow!");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to submit bid");
    } finally {
      setSubmitting(false);
    }
  };

  const VENDOR_PORTAL_DEMO_SCRIPT: DemoScript = {
    pageTitle: "Vendor Vault & Two-Envelope Cryptographic Bidding",
    badge: "SHA-256 Bid Escrow",
    whatIsDone: "The contractor submitted a sealed commercial proposal. The system generated a SHA-256 hash commitment of the financial envelope. The price stays locked until the official dual-key unsealing ceremony.",
    whyDone: "In corrupt manual tenders or unsealed portals, dishonest officials peek at competitor bids before deadlines and leak numbers to favored bidders. Sealed-bid escrow mathematically prevents premature price leakage.",
    useAndImpact: "Enforces fair play by ensuring bid amounts are mathematically concealed until official public opening.",
    examinerScript: "Respected examiners, our Vendor Vault enforces two-envelope sealed bidding. The financial bid is hashed into an immutable SHA-256 commitment receipt. It is impossible for any insider to inspect bid values before the official opening ceremony.",
  };

  const handleRunDemo = async () => {
    handleTenderSelect(458);
    handleVendorSelect(1);
    applyBidStrategy("competitive");
  };

  return (
    <div className="space-y-6">
      {/* 1-Click Examiner Demo Banner */}
      <ExaminerDemoBanner
        script={VENDOR_PORTAL_DEMO_SCRIPT}
        onRunDemo={handleRunDemo}
        isRunning={submitting}
      />

      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Vendor Governance &amp; Bidding Suite
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 flex items-center gap-1">
              <ShieldCheck size={12} /> Two-Envelope Sealed Bidding
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white mt-1">
            Vendor Cryptographic Vault &amp; Sealed Bidder Portal
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
            Submit sealed commercial proposals with mathematical SHA-256 financial envelope commitments to prevent leakages prior to the official opening ceremony.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Bid Submission Form */}
        <div className="lg:col-span-2 bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-6 shadow-card">
          <div className="flex items-center gap-2 pb-3 mb-4 border-b border-surface-200 dark:border-navy-800">
            <Lock size={16} className="text-indigo-500" />
            <h3 className="text-sm font-bold text-surface-900 dark:text-white">
              Cryptographic Sealed-Bid Submission
            </h3>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Department Filter & Tender Selector */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  1. Filter Department:
                </label>
                <select
                  value={selectedDept}
                  onChange={e => setSelectedDept(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
                >
                  <option value="all">All Departments</option>
                  <option value="National Roads Authority">National Roads Authority</option>
                  <option value="Ministry of Finance">Ministry of Finance</option>
                  <option value="Department of Information Technology">Department of Information Technology</option>
                  <option value="Department of Defence">Department of Defence</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  2. Select Target Procurement Tender:
                </label>
                <select
                  value={tenderId}
                  onChange={e => handleTenderSelect(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
                >
                  {availableTenders.map(t => (
                    <option key={t.id} value={t.id}>{t.title}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Vendor Selector & Signer */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  3. Bidding Contractor (Vendor Identity):
                </label>
                <select
                  value={vendorId}
                  onChange={e => handleVendorSelect(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
                >
                  {PRESET_VENDORS.map(v => (
                    <option key={v.id} value={v.id}>{v.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  Authorized Signer / Representative:
                </label>
                <input
                  type="text"
                  required
                  value={authorizedSigner}
                  onChange={e => setAuthorizedSigner(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white"
                />
              </div>
            </div>

            {/* Price Strategy Shortcuts & Financial Amount */}
            <div className="p-3 rounded-xl bg-surface-200/40 dark:bg-navy-950/40 border border-surface-200 dark:border-navy-800 space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-surface-700 dark:text-navy-300">
                  Quick Bid Price Strategy:
                </label>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => applyBidStrategy("competitive")}
                    className="px-2 py-1 rounded text-[11px] font-bold bg-emerald-500/10 text-emerald-500 hover:bg-emerald-500/20"
                  >
                    Competitive (-10%)
                  </button>
                  <button
                    type="button"
                    onClick={() => applyBidStrategy("benchmark")}
                    className="px-2 py-1 rounded text-[11px] font-bold bg-indigo-500/10 text-indigo-500 hover:bg-indigo-500/20"
                  >
                    Fair Benchmark (-2%)
                  </button>
                  <button
                    type="button"
                    onClick={() => applyBidStrategy("cover")}
                    className="px-2 py-1 rounded text-[11px] font-bold bg-red-500/10 text-red-500 hover:bg-red-500/20"
                  >
                    Inflated Cover (+15%)
                  </button>
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  Financial Bid Amount ($ USD)
                </label>
                <div className="relative">
                  <DollarSign size={14} className="absolute left-3 top-2.5 text-surface-400 dark:text-navy-500" />
                  <input
                    type="number"
                    required
                    step="1"
                    value={financialAmount}
                    onChange={e => setFinancialAmount(Number(e.target.value))}
                    className="w-full pl-8 pr-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-mono font-bold"
                  />
                </div>
                <span className="text-[10px] text-surface-400 dark:text-navy-500 block mt-1">
                  Financial payload is cryptographically hashed with SHA-256 and locked in escrow until the dual-key opening ceremony.
                </span>
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                Technical Envelope Proposal Summary
              </label>
              <textarea
                rows={4}
                required
                value={technicalProposal}
                onChange={e => setTechnicalProposal(e.target.value)}
                className="w-full p-3 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500 resize-none font-sans"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white shadow-md flex items-center justify-center gap-2 transition-all hover:scale-[1.01]"
            >
              {submitting ? "Sealing & Committing Envelope..." : "Commit Sealed Bid into Escrow"}
            </button>
          </form>

          {receipt && (
            <div className="mt-5 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs space-y-2">
              <div className="flex items-center gap-2 font-bold text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 size={16} />
                Bid Sealed in Cryptographic Escrow
              </div>
              <div className="text-[11px] text-surface-700 dark:text-navy-200 space-y-1 font-mono">
                <div>Receipt: <b className="text-surface-900 dark:text-white">{receipt.receipt_number}</b></div>
                <div>Financial Hash: <b className="text-emerald-500">{receipt.financial_hash_commitment}</b></div>
                <div>Bidder: {receipt.vendor_name}</div>
                <div>Status: <span className="px-1.5 py-0.5 rounded bg-emerald-500 text-white font-bold text-[10px]">COMMITTED</span></div>
              </div>
            </div>
          )}
        </div>

        {/* Right: Vendor KYC & Vault Info */}
        <div className="space-y-6">
          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card space-y-3">
            <div className="flex items-center gap-2 pb-2 border-b border-surface-200 dark:border-navy-800">
              <UserCheck size={16} className="text-emerald-500" />
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                KYC Verification Status
              </h3>
            </div>
            <div className="p-3 rounded-xl bg-surface-200/40 dark:bg-navy-950/40 border border-surface-200 dark:border-navy-800 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-surface-500 dark:text-navy-400">Corporate Registry:</span>
                <span className="font-bold text-emerald-500">VERIFIED</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-surface-500 dark:text-navy-400">Director Disclosures:</span>
                <span className="font-bold text-emerald-500">ON RECORD</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-surface-500 dark:text-navy-400">Blacklist Status:</span>
                <span className="font-bold text-emerald-500">CLEAN / COMPLIANT</span>
              </div>
            </div>
          </div>

          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card text-xs text-surface-600 dark:text-navy-300 space-y-2">
            <div className="flex items-center gap-2 font-bold text-surface-800 dark:text-navy-100">
              <ShieldCheck size={16} className="text-indigo-500" />
              Two-Envelope Cryptographic Integrity
            </div>
            <p className="leading-relaxed">
              Under public procurement regulations, your financial proposal is encrypted and commitment-hashed. Government officials cannot open or view commercial pricing before the statutory deadline ceremony.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
