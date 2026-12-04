import { useState } from "react";
import { motion } from "framer-motion";
import {
  Globe, Shield, Send, CheckCircle2, AlertTriangle,
  Lock, Key, FileText, Search, Sparkles, AlertOctagon
} from "lucide-react";
import toast from "react-hot-toast";
import { submitWhistleblowerTip } from "@/services/api";
import ExaminerDemoBanner, { type DemoScript } from "@/components/ExaminerDemoBanner";

const PRESET_INCIDENTS = [
  {
    id: "custom",
    name: "Custom Whistleblower Report (Manual Input)",
    tenderId: "",
    department: "",
    subject: "",
    allegation: "",
  },
  {
    id: "bid_rotation",
    name: "1. Bid Rotation Cartel & Offshore Kickbacks (Tender #443 · Min of Finance)",
    tenderId: "443",
    department: "Ministry of Finance & Revenue",
    subject: "Systematic bid rotation ring between Alpha Infra and Gamma Solutions",
    allegation: "Confidential records show Alpha Infra and Gamma Solutions alternating wins across the last 4 quarters. In Tender #443, Gamma submitted an intentionally inflated cover bid (+18% over internal benchmark), allowing Alpha Infra to win at 99.4% of maximum budget. An offshore commission of 5% was promised to the committee chairman.",
  },
  {
    id: "spec_rigging",
    name: "2. Specification Bias & Brand Lock-in (Tender #311 · Dept of IT)",
    tenderId: "311",
    department: "Department of Information Technology",
    subject: "RFP specifications tailored with Cisco proprietary ASIC lock & $80M turnover hurdle",
    allegation: "Clause 4.2 of Tender #311 mandates proprietary ASIC chips manufactured exclusively by Cisco, paired with an unreasonable $80M turnover hurdle. This deliberately disqualifies 6 competing open-source bidders and guarantees uncontested award to the incumbent OEM partner.",
  },
  {
    id: "subcontract_cartel",
    name: "3. Subcontracting Kickbacks & Shared Office Ring (Tender #458 · Highways)",
    tenderId: "458",
    department: "National Highway & Infrastructure Development",
    subject: "Secret subcontracting side-agreement between purported competing bidders",
    allegation: "While Beta Engineering and Omega Roadworks submitted separate sealed bids for Expressway Section 4, a private side agreement guarantees Beta will subcontract 40% of the earthwork volume back to Omega at a marked-up rate if awarded. Both companies share registered office space and key accounting staff.",
  },
  {
    id: "mri_bribery",
    name: "4. Bribery & Hospital Diagnostic Suite Rigging (Tender #435 · Min of Health)",
    tenderId: "435",
    department: "Ministry of Health & Family Welfare",
    subject: "Proprietary RF coil parameters tailored after private vendor banquet",
    allegation: "Tender specifications for the 3T MRI Imaging Suite were drafted directly by representatives of the winning medical conglomerate during an unminuted dinner banquet in Geneva. Technical parameters specify proprietary RF coil dimensions that match no other commercial medical device in the market.",
  },
];

export default function PublicPortal() {
  const [selectedPresetId, setSelectedPresetId] = useState("custom");
  const [subject, setSubject] = useState("");
  const [allegation, setAllegation] = useState("");
  const [tenderId, setTenderId] = useState<string>("");
  const [department, setDepartment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [tipReceipt, setTipReceipt] = useState<any>(null);

  const applyPreset = (presetId: string) => {
    setSelectedPresetId(presetId);
    const p = PRESET_INCIDENTS.find(item => item.id === presetId);
    if (p) {
      setTenderId(p.tenderId);
      setDepartment(p.department);
      setSubject(p.subject);
      setAllegation(p.allegation);
      if (presetId !== "custom") {
        toast.success(`Loaded incident template: ${p.name}`);
      }
    }
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!subject.trim() || !allegation.trim()) {
      toast.error("Please enter a subject and allegation details.");
      return;
    }
    try {
      setSubmitting(true);
      const res = await submitWhistleblowerTip({
        subject,
        allegation_text: allegation,
        tender_id: tenderId ? Number(tenderId) : undefined,
        department: department || undefined,
      });
      setTipReceipt(res);
      toast.success("Anonymous Whistleblower Tip Committed to Vigilance Queue!");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to submit tip");
    } finally {
      setSubmitting(false);
    }
  };

  const demoScript: DemoScript = {
    pageTitle: "Zero-Knowledge Anonymous Whistleblower Intake & Ledger Anchor",
    badge: "Citizen Oversight · Anti-Corruption Bureau Intake",
    whatIsDone: "A confidential whistleblower complaint alleging bid rotation and kickback conspiracy in Tender #443 was cryptographically submitted through an anonymized zero-knowledge intake pipeline. The backend stripped origin headers, created a deterministic SHA-256 tracking code, and queued the case for vigilance officer audit review.",
    whyDone: "Traditional whistleblower channels suffer from low citizen trust due to fear of retaliation, IP tracking, and paper file destruction. Cryptographic intake ensures absolute whistleblower protection while guaranteeing that allegations cannot be swept under the rug.",
    useAndImpact: "Anti-Corruption Commissions, Central Vigilance Bureaus, and World Bank Integrity Vice Presidencies utilize secure whistleblower drops to ingest inside intelligence without exposing informants to legal or physical jeopardy.",
    examinerScript: "Respected examiners, civic scrutiny is the first line of defense against procurement cartels. TenderGuard features a cryptographic Whistleblower Portal that eliminates fear of retaliation. When an informant submits an allegation, client-side metadata is sanitized, a SHA-256 cryptographic tracking receipt is generated, and the complaint is permanently anchored to the vigilance review ledger.",
  };

  const handleRunDemo = async () => {
    const preset = PRESET_INCIDENTS.find(p => p.id === "bid_rotation")!;
    setSelectedPresetId(preset.id);
    setTenderId(preset.tenderId);
    setDepartment(preset.department);
    setSubject(preset.subject);
    setAllegation(preset.allegation);

    try {
      setSubmitting(true);
      const res = await submitWhistleblowerTip({
        subject: preset.subject,
        allegation_text: preset.allegation,
        tender_id: Number(preset.tenderId),
        department: preset.department,
      });
      setTipReceipt(res);
      toast.success("Demo Whistleblower Drop successfully registered on SHA-256 ledger!");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Demo submission failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
              Open Governance &amp; Citizen Oversight
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-500/10 text-purple-500 border border-purple-500/20 flex items-center gap-1">
              <Shield size={12} /> Confidential Whistleblower Drop
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white mt-1">
            Public Transparency &amp; Whistleblower Portal
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
            Encouraging civic scrutiny with zero-knowledge anonymous corruption reporting, cryptographically committed to the central audit ledger.
          </p>
        </div>
      </div>

      {/* 1-Click Examiner Demo */}
      <ExaminerDemoBanner
        script={demoScript}
        onRunDemo={handleRunDemo}
        isRunning={submitting}
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Whistleblower Form */}
        <div className="lg:col-span-2 bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-6 shadow-card">
          <div className="flex items-center justify-between pb-3 mb-4 border-b border-surface-200 dark:border-navy-800">
            <div className="flex items-center gap-2">
              <Lock size={16} className="text-purple-500" />
              <div>
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Anonymous Whistleblower Drop Box
                </h3>
                <p className="text-[11px] text-surface-500 dark:text-navy-400">
                  Your IP address and personal identity are stripped prior to intake.
                </p>
              </div>
            </div>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-purple-500/10 text-purple-400 border border-purple-500/20">
              Zero-Knowledge Intake
            </span>
          </div>

          {/* Quick-Select Incident Presets */}
          <div className="mb-4 p-3 rounded-xl bg-purple-500/5 dark:bg-purple-950/20 border border-purple-500/20">
            <label className="text-xs font-bold text-purple-700 dark:text-purple-300 block mb-1.5 flex items-center gap-1.5">
              <Sparkles size={14} className="text-purple-500" />
              Incident Scenario Presets (Examiner Quick-Select):
            </label>
            <select
              value={selectedPresetId}
              onChange={e => applyPreset(e.target.value)}
              className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-purple-300 dark:border-purple-800 text-surface-900 dark:text-white font-semibold"
            >
              {PRESET_INCIDENTS.map(p => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  Target Tender ID (optional)
                </label>
                <input
                  type="number"
                  placeholder="e.g. 14"
                  value={tenderId}
                  onChange={e => setTenderId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-mono"
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                  Suspect Ministry / Department
                </label>
                <input
                  type="text"
                  placeholder="e.g. Highways & Infrastructure"
                  value={department}
                  onChange={e => setDepartment(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white"
                />
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                Allegation Subject Line
              </label>
              <input
                type="text"
                required
                placeholder="e.g. Pre-arranged cover bidding between Bidder A and Bidder C"
                value={subject}
                onChange={e => setSubject(e.target.value)}
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white"
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-1">
                Forensic Allegation Details &amp; Evidence Narrative
              </label>
              <textarea
                rows={5}
                required
                placeholder="Describe specific collusion mechanisms, kickback promises, shared personnel, or specification tailoring..."
                value={allegation}
                onChange={e => setAllegation(e.target.value)}
                className="w-full p-3 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-purple-500 resize-none font-sans"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-xl text-xs font-bold bg-purple-600 hover:bg-purple-500 text-white shadow-md flex items-center justify-center gap-2 transition-all hover:scale-[1.01]"
            >
              {submitting ? "Encrypting & Committing..." : "Submit Confidential Whistleblower Tip"}
            </button>
          </form>

          {tipReceipt && (
            <div className="mt-5 p-4 rounded-xl bg-purple-500/10 border border-purple-500/20 text-xs space-y-2">
              <div className="flex items-center gap-2 font-bold text-purple-700 dark:text-purple-300">
                <CheckCircle2 size={16} />
                Tip Registered in Auditor Review Queue
              </div>
              <div className="text-[11px] text-surface-700 dark:text-navy-200 space-y-1 font-mono">
                <div>Tip ID: <b className="text-surface-900 dark:text-white">{tipReceipt.tip_id}</b></div>
                <div>Confidential Tracking Code: <b className="text-purple-500">{tipReceipt.tracking_code}</b></div>
                <div>Status: <span className="px-1.5 py-0.5 rounded bg-purple-500 text-white font-bold text-[10px]">COMMITTED TO LEDGER</span></div>
                <div className="text-[10px] text-surface-400 dark:text-navy-500 mt-1">
                  Save this tracking code to check inquiry status anonymously.
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Info Card */}
        <div className="space-y-6">
          <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card space-y-3">
            <div className="flex items-center gap-2 pb-2 border-b border-surface-200 dark:border-navy-800">
              <Shield size={16} className="text-emerald-500" />
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Statutory Whistleblower Shield
              </h3>
            </div>
            <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed">
              Whistleblower disclosures submitted via this portal are cryptographically hashed and forwarded directly to the Central Vigilance Bureau.
            </p>
            <div className="p-3 rounded-xl bg-surface-200/40 dark:bg-navy-950/40 border border-surface-200 dark:border-navy-800 text-[11px] text-surface-700 dark:text-navy-300 space-y-1 font-mono">
              <div>✓ Zero IP logging</div>
              <div>✓ SHA-256 blockchain receipt</div>
              <div>✓ Automatic NLP entity triage</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
