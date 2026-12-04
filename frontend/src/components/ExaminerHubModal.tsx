/**
 * Global Examiner Hub Modal & Viva Walkthrough Launcher
 *
 * Allows anyone to launch 1-click demos for any of the 8 core features
 * and view the exact speaking scripts from anywhere in the application.
 */
import { motion, AnimatePresence } from "framer-motion";
import { useNavigate } from "react-router-dom";
import {
  Sparkles, Play, Award, X, Share2, Network, Sliders,
  Database, Cpu, Building2, CheckSquare, ArrowRight,
  ShieldAlert, BookOpen, Layers
} from "lucide-react";

interface FeatureDemo {
  id: string;
  title: string;
  claim?: string;
  route: string;
  summary: string;
  icon: React.ReactNode;
  color: string;
}

const DEMO_FEATURES: FeatureDemo[] = [
  {
    id: "collusion",
    title: "Collusion Network & Cartel Drift",
    claim: "Patent Claim 1",
    route: "/collusion?autoDemo=true",
    summary: "Louvain community graph clustering & temporal drift detecting secretly colluding bidding rings.",
    icon: <Share2 size={18} />,
    color: "from-indigo-600 to-indigo-500",
  },
  {
    id: "counterfactual",
    title: "Prescriptive Remediation & What-If",
    claim: "Patent Claim 2",
    route: "/tenders/458?autoDemo=true",
    summary: "Mathematical counterfactual directives & live what-if sliders to bring high-risk tenders into statutory compliance.",
    icon: <Sliders size={18} />,
    color: "from-purple-600 to-purple-500",
  },
  {
    id: "contagion",
    title: "Risk Contagion Heatmap",
    claim: "Patent Claim 3",
    route: "/contagion?autoDemo=true",
    summary: "Bipartite epidemiological diffusion exposing super-spreader vendors infecting multiple ministries.",
    icon: <Network size={18} />,
    color: "from-amber-600 to-amber-500",
  },
  {
    id: "simulator",
    title: "Adversarial Bid-Rigging Simulator",
    claim: "Patent Claim 4",
    route: "/simulator?autoDemo=true",
    summary: "Monte Carlo stress-test proving model retention under 20% adversarial decoy price noise.",
    icon: <Sliders size={18} />,
    color: "from-rose-600 to-rose-500",
  },
  {
    id: "integrity",
    title: "SHA-256 Blockchain Audit Chain",
    claim: "Patent Claim 5",
    route: "/integrity?autoDemo=true",
    summary: "Immutable backward-linked hash chain with live tamper attack simulation and cryptographic proof.",
    icon: <Database size={18} />,
    color: "from-emerald-600 to-emerald-500",
  },
  {
    id: "model-studio",
    title: "AI Model Studio (31k GeBIZ Corpus)",
    claim: "0.9997 ROC-AUC",
    route: "/model-studio?autoDemo=true",
    summary: "Production XGBoost classifier evaluation, 5-Fold Stratified Cross-Validation & SHAP importances.",
    icon: <Cpu size={18} />,
    color: "from-blue-600 to-blue-500",
  },
  {
    id: "spec-scanner",
    title: "AI Specification Bias Scanner",
    claim: "NLP Anti-Locking",
    route: "/portal/authority?autoDemo=true",
    summary: "Real-time scanner catching vendor-locking clauses, brand-locking (Cisco), and discriminatory criteria.",
    icon: <Building2 size={18} />,
    color: "from-cyan-600 to-cyan-500",
  },
  {
    id: "vendor-category",
    title: "Vendor Category-Wise Audit",
    claim: "Sectoral Intelligence",
    route: "/vendors/1?autoDemo=true",
    summary: "Grouping all 27 bids of Baldwin Ltd by industrial sectors to expose domain-specific win monopolies.",
    icon: <Layers size={18} />,
    color: "from-violet-600 to-violet-500",
  },
  {
    id: "review-queue",
    title: "Human-in-the-Loop Triage Queue",
    claim: "Vigilance Bureau",
    route: "/review-queue?autoDemo=true",
    summary: "Auditor review workbench with priority risk queues and statutory blockchain-sealed case notes.",
    icon: <CheckSquare size={18} />,
    color: "from-teal-600 to-teal-500",
  },
];

interface Props {
  open: boolean;
  onClose: () => void;
}

export default function ExaminerHubModal({ open, onClose }: Props) {
  const navigate = useNavigate();

  const handleLaunch = (route: string) => {
    onClose();
    navigate(route);
  };

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-950/80 backdrop-blur-md overflow-y-auto">
          <motion.div
            initial={{ opacity: 0, scale: 0.93, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.93, y: 20 }}
            className="w-full max-w-4xl rounded-2xl bg-navy-900 border border-indigo-500/40 shadow-2xl overflow-hidden my-8"
          >
            {/* Header */}
            <div className="p-5 border-b border-navy-800 bg-gradient-to-r from-navy-900 via-indigo-950/60 to-navy-900 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 via-purple-600 to-pink-600 flex items-center justify-center text-white shadow-glow-indigo">
                  <Sparkles size={22} />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-base font-extrabold text-white">
                      Examiner Demo Center &amp; Viva Launcher
                    </h2>
                    <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 uppercase">
                      All 8 Features
                    </span>
                  </div>
                  <p className="text-xs text-navy-400 mt-0.5">
                    Click any feature below to automatically navigate, execute the live demo, and view the word-for-word viva speaking script.
                  </p>
                </div>
              </div>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg text-navy-400 hover:text-white hover:bg-navy-800 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            {/* Grid of features */}
            <div className="p-6 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 max-h-[70vh] overflow-y-auto">
              {DEMO_FEATURES.map(feat => (
                <div
                  key={feat.id}
                  className="rounded-xl border border-navy-800 bg-navy-850/60 hover:bg-navy-800/80 p-4 transition-all hover:border-indigo-500/40 flex flex-col justify-between group"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <div className={`w-8 h-8 rounded-lg bg-gradient-to-tr ${feat.color} flex items-center justify-center text-white shadow-sm`}>
                        {feat.icon}
                      </div>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-300 border border-indigo-500/20">
                        {feat.claim}
                      </span>
                    </div>
                    <h3 className="text-sm font-bold text-white group-hover:text-indigo-300 transition-colors">
                      {feat.title}
                    </h3>
                    <p className="text-xs text-navy-400 line-clamp-2">
                      {feat.summary}
                    </p>
                  </div>

                  <button
                    onClick={() => handleLaunch(feat.route)}
                    className="mt-4 w-full py-2 px-3 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-500 transition-colors flex items-center justify-center gap-1.5 shadow-sm"
                  >
                    <Play size={12} className="fill-white" /> Launch Live Demo
                  </button>
                </div>
              ))}
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-navy-800 bg-navy-950/60 flex items-center justify-between text-xs text-navy-400">
              <span>Ready for examination presentation with zero manual data entry.</span>
              <button
                onClick={onClose}
                className="px-4 py-1.5 rounded-xl text-xs font-bold text-white bg-navy-800 hover:bg-navy-700 transition-colors"
              >
                Close
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
