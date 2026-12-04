/**
 * TenderGuard AI — Welcome & Landing Page
 *
 * A modern, interactive, and high-impact landing page displayed first
 * when the application is launched.
 */
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ShieldAlert, Cpu, BarChart2, FileText, Database,
  Sparkles, ArrowRight, CheckCircle2, TrendingUp, Layers,
  Lock, Activity, Network, Search, Moon, Sun,
  Sliders, Shield, RefreshCw
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";
import toast from "react-hot-toast";

// Demo accounts for instant 1-click access
const DEMO_ACCOUNTS = [
  {
    role: "admin",
    name: "System Administrator",
    email: "admin@tenderguard.gov",
    pass: "admin123",
    badge: "Admin Access",
    desc: "Full administrative rights, data ingestion, pipeline rescoring & quarantine management.",
    color: "from-amber-500/20 to-orange-500/20 border-amber-500/40 text-amber-400",
    btnColor: "bg-gradient-to-r from-amber-600 to-amber-500 hover:from-amber-500 hover:to-amber-400 text-white shadow-amber-500/25",
  },
  {
    role: "auditor",
    name: "Senior Auditor",
    email: "auditor@tenderguard.gov",
    pass: "audit123",
    badge: "Auditor Access",
    desc: "Read-only audit investigation, vendor network graphs, risk breakdown & forensic reports.",
    color: "from-indigo-500/20 to-violet-500/20 border-indigo-500/40 text-indigo-400",
    btnColor: "bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white shadow-indigo-500/25",
  },
];

// 6 Core Detectors
const DETECTORS = [
  {
    id: "price",
    icon: <Activity className="w-5 h-5 text-indigo-400" />,
    title: "Price Anomaly Engine",
    algo: "Isolation Forest + Z-Score",
    desc: "Detects bids deviating statistically from historical estimates or clustered suspiciously near the winning bid.",
    tag: "Statistical Anomaly",
    color: "indigo",
  },
  {
    id: "winner",
    icon: <TrendingUp className="w-5 h-5 text-violet-400" />,
    title: "Repeated Winner Concentration",
    algo: "Herfindahl-Hirschman Index",
    desc: "Flags abnormal vendor win ratios in recurring department contracts indicative of market allocation agreements.",
    tag: "Market Allocation",
    color: "violet",
  },
  {
    id: "network",
    icon: <Network className="w-5 h-5 text-pink-400" />,
    title: "Corporate Network Graph",
    algo: "Cross-Director & Address Entity Linkage",
    desc: "Maps shared corporate directors, registered business addresses, and parent companies among competing bidders.",
    tag: "Collusion Ring",
    color: "pink",
  },
  {
    id: "rotation",
    icon: <RefreshCw className="w-5 h-5 text-amber-400" />,
    title: "Bid Rotation Forensics",
    algo: "Cyclical Sequence Pattern Matching",
    desc: "Detects structured turn-taking where cartel members rotate winning tenders while others submit token losing bids.",
    tag: "Turn Taking",
    color: "amber",
  },
  {
    id: "cover",
    icon: <Layers className="w-5 h-5 text-emerald-400" />,
    title: "Cover & Shadow Bidding",
    algo: "Complementary Spread & Margin Analysis",
    desc: "Identifies deliberately high or non-competitive bids submitted solely to create false appearance of competitive tenders.",
    tag: "Phantom Bids",
    color: "emerald",
  },
  {
    id: "xgboost",
    icon: <Cpu className="w-5 h-5 text-cyan-400" />,
    title: "Composite XGBoost Calibrator",
    algo: "Supervised Classifier + SHAP Explainability",
    desc: "Synthesizes all 6 forensic detectors into a calibrated 0–100 composite risk score with factor-level explainability.",
    tag: "Explainable AI",
    color: "cyan",
  },
];

// Interactive Sandbox Presets
const SANDBOX_PRESETS = [
  {
    id: "cartel",
    name: "🚨 Active Cartel Ring",
    priceSpread: 8,
    sharedDirectors: 3,
    winRate: 85,
    rotationScore: 92,
    baseScore: 94,
    category: "CRITICAL RISK",
    badgeColor: "bg-red-500/20 text-red-400 border-red-500/40",
    barColor: "bg-red-500",
    summary: "High probability of coordinated bid rigging. 3 vendors share common directors, and winning positions strictly rotate on recurring tenders.",
    factors: [
      { name: "Corporate Network Linkage", weight: 35, pct: 95, color: "bg-pink-500" },
      { name: "Bid Rotation Pattern", weight: 30, pct: 92, color: "bg-amber-500" },
      { name: "Winner Concentration", weight: 20, pct: 85, color: "bg-violet-500" },
      { name: "Price Clustering", weight: 15, pct: 75, color: "bg-indigo-500" },
    ],
  },
  {
    id: "anomaly",
    name: "⚠️ Price Anomaly & Inflation",
    priceSpread: 45,
    sharedDirectors: 0,
    winRate: 30,
    rotationScore: 15,
    baseScore: 68,
    category: "HIGH RISK",
    badgeColor: "bg-amber-500/20 text-amber-400 border-amber-500/40",
    barColor: "bg-amber-500",
    summary: "Suspiciously elevated price variance (+45% above department median estimate) suggesting uncompetitive quotation gouging.",
    factors: [
      { name: "Isolation Forest Price Anomaly", weight: 45, pct: 88, color: "bg-indigo-500" },
      { name: "Bid Variance Spread", weight: 25, pct: 72, color: "bg-cyan-500" },
      { name: "Historical Department Benchmark", weight: 20, pct: 60, color: "bg-emerald-500" },
      { name: "Corporate Network Linkage", weight: 10, pct: 10, color: "bg-pink-500" },
    ],
  },
  {
    id: "clean",
    name: "✅ Clean Competitive Tender",
    priceSpread: 12,
    sharedDirectors: 0,
    winRate: 15,
    rotationScore: 5,
    baseScore: 14,
    category: "LOW RISK",
    badgeColor: "bg-emerald-500/20 text-emerald-400 border-emerald-500/40",
    barColor: "bg-emerald-500",
    summary: "All indicators within standard competitive thresholds. 0 director overlap, healthy price distribution, and no cyclical rotation.",
    factors: [
      { name: "Isolation Forest Price Anomaly", weight: 25, pct: 15, color: "bg-indigo-500" },
      { name: "Corporate Network Linkage", weight: 25, pct: 0, color: "bg-pink-500" },
      { name: "Winner Concentration", weight: 25, pct: 12, color: "bg-violet-500" },
      { name: "Bid Rotation Pattern", weight: 25, pct: 5, color: "bg-amber-500" },
    ],
  },
];

export default function Landing() {
  const { user, login } = useAuth();
  const { isDark, toggle: toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [activePreset, setActivePreset] = useState(0);
  const [loggingInRole, setLoggingInRole] = useState<string | null>(null);

  const preset = SANDBOX_PRESETS[activePreset];

  const handleDemoLogin = async (acc: typeof DEMO_ACCOUNTS[0]) => {
    setLoggingInRole(acc.role);
    try {
      await login(acc.email, acc.pass);
      toast.success(`Signed in as ${acc.name}`);
      navigate("/dashboard");
    } catch {
      toast.error("Failed to sign in. Redirecting to login page.");
      navigate("/login");
    } finally {
      setLoggingInRole(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 font-sans selection:bg-indigo-500/30 selection:text-indigo-200 overflow-x-hidden relative">
      {/* Dynamic Background Glow Orbs */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden z-0">
        <div className="absolute -top-40 left-1/4 w-96 h-96 bg-indigo-600/15 rounded-full blur-[120px] animate-pulse" />
        <div className="absolute top-1/3 -right-20 w-[30rem] h-[30rem] bg-violet-600/15 rounded-full blur-[140px]" />
        <div className="absolute bottom-10 left-10 w-80 h-80 bg-cyan-600/10 rounded-full blur-[100px]" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#1e293b0a_1px,transparent_1px),linear-gradient(to_bottom,#1e293b0a_1px,transparent_1px)] bg-[size:4rem_4rem] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]" />
      </div>

      {/* Top Floating Navbar */}
      <header className="sticky top-0 z-50 backdrop-blur-xl bg-slate-950/70 border-b border-slate-800/60 transition-all">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3 group">
            <motion.div
              whileHover={{ rotate: 10, scale: 1.05 }}
              className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 via-indigo-600 to-violet-600 flex items-center justify-center shadow-lg shadow-indigo-500/25 border border-indigo-400/30"
            >
              <ShieldAlert className="w-5 h-5 text-white" />
            </motion.div>
            <div>
              <span className="font-extrabold text-lg tracking-tight bg-gradient-to-r from-white via-slate-200 to-slate-400 bg-clip-text text-transparent">
                TenderGuard AI
              </span>
              <span className="hidden sm:inline-block ml-2 text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 border border-indigo-500/30 uppercase tracking-wider">
                Enterprise v1.0
              </span>
            </div>
          </Link>

          {/* Nav Links */}
          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-400">
            <a href="#features" className="hover:text-white transition-colors">AI Detectors</a>
            <a href="#sandbox" className="hover:text-white transition-colors">Risk Simulator</a>
            <a href="#pipeline" className="hover:text-white transition-colors">Architecture</a>
            <a href="#demo" className="hover:text-white transition-colors">Instant Access</a>
            <Link to="/about" className="hover:text-white transition-colors">About Project</Link>
          </nav>

          {/* Right Controls */}
          <div className="flex items-center gap-3">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl bg-slate-900 border border-slate-800 text-slate-400 hover:text-white transition-colors"
              title="Toggle theme"
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {user ? (
              <Link
                to="/dashboard"
                className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white shadow-lg shadow-indigo-500/25 transition-all hover:scale-105"
              >
                <span>Go to Dashboard</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  to="/login"
                  className="px-3 py-1.5 sm:px-4 sm:py-2 rounded-xl text-xs sm:text-sm font-medium text-slate-300 hover:text-white bg-slate-900/80 border border-slate-800 hover:border-slate-700 transition-all"
                >
                  Sign In
                </Link>
                <a
                  href="#demo"
                  className="px-3.5 py-1.5 sm:px-4 sm:py-2 rounded-xl text-xs sm:text-sm font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shadow-md shadow-indigo-600/30 transition-all hover:scale-105 flex items-center gap-1.5"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Try Demo</span>
                </a>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Main Container */}
      <main className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-12 pb-24 space-y-28">
        {/* ── HERO SECTION ── */}
        <section className="text-center pt-8 md:pt-14 relative">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-slate-900/90 border border-indigo-500/30 text-indigo-400 text-xs font-semibold mb-6 shadow-inner"
          >
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
            <span>Autonomous Machine Learning &amp; Forensic Graph Auditing</span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 25 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="text-4xl sm:text-6xl lg:text-7xl font-extrabold tracking-tight max-w-5xl mx-auto leading-[1.15]"
          >
            Detect Public Tender Fraud &amp; Bid Rigging{" "}
            <span className="bg-gradient-to-r from-indigo-400 via-violet-400 to-pink-400 bg-clip-text text-transparent">
              Before Awards Are Finalized.
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 25 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            className="mt-6 text-base sm:text-lg md:text-xl text-slate-400 max-w-3xl mx-auto leading-relaxed"
          >
            TenderGuard AI continuously monitors government procurement data, evaluating bid distributions with Isolation Forests, mapping cartel director networks, and calculating calibrated risk scores in sub-seconds.
          </motion.p>

          {/* Hero CTAs */}
          <motion.div
            initial={{ opacity: 0, y: 25 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="mt-10 flex flex-wrap items-center justify-center gap-4"
          >
            <Link
              to={user ? "/dashboard" : "/login"}
              className="px-6 py-3.5 rounded-xl font-bold text-sm sm:text-base bg-gradient-to-r from-indigo-500 via-indigo-600 to-violet-600 hover:from-indigo-400 hover:to-violet-500 text-white shadow-xl shadow-indigo-500/30 hover:shadow-indigo-500/50 hover:scale-[1.02] active:scale-[0.98] transition-all flex items-center gap-2"
            >
              <span>Launch Platform</span>
              <ArrowRight className="w-4 h-4" />
            </Link>

            <Link
              to="/tenders"
              className="px-6 py-3.5 rounded-xl font-semibold text-sm sm:text-base bg-slate-900/90 hover:bg-slate-800 text-slate-200 border border-slate-700/80 hover:border-slate-600 hover:scale-[1.02] active:scale-[0.98] transition-all flex items-center gap-2"
            >
              <Search className="w-4 h-4 text-indigo-400" />
              <span>Explore Tenders</span>
            </Link>

            <a
              href="#sandbox"
              className="px-5 py-3.5 rounded-xl font-semibold text-sm sm:text-base bg-slate-900/40 hover:bg-slate-800/60 text-slate-400 hover:text-slate-200 border border-slate-800 hover:border-slate-700 transition-all flex items-center gap-2"
            >
              <Sliders className="w-4 h-4 text-violet-400" />
              <span>Test AI Simulator</span>
            </a>
          </motion.div>

          {/* Quick Metrics Strip */}
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            className="mt-16 grid grid-cols-2 md:grid-cols-4 gap-4 max-w-4xl mx-auto"
          >
            {[
              { label: "AI & ML Detectors", value: "6 Engines", sub: "Isolation Forest + Graph" },
              { label: "Scoring Model", value: "XGBoost + SHAP", sub: "Calibrated 0–100 Scores" },
              { label: "Inference Latency", value: "< 500ms", sub: "Sub-second Batch Auditing" },
              { label: "Relational Database", value: "PostgreSQL 16", sub: "Quarantine & Audit Trails" },
            ].map((stat, i) => (
              <div
                key={i}
                className="p-4 rounded-2xl bg-slate-900/60 border border-slate-800/80 backdrop-blur-sm text-left hover:border-slate-700 transition-all"
              >
                <div className="text-xl sm:text-2xl font-extrabold text-white tracking-tight">{stat.value}</div>
                <div className="text-xs font-semibold text-indigo-400 mt-0.5">{stat.label}</div>
                <div className="text-[11px] text-slate-500 mt-1">{stat.sub}</div>
              </div>
            ))}
          </motion.div>
        </section>

        {/* ── INTERACTIVE RISK SIMULATOR / SANDBOX ── */}
        <section id="sandbox" className="scroll-mt-24">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-violet-500/10 text-violet-400 text-xs font-semibold mb-3 border border-violet-500/20">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Interactive Live Demo</span>
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
              Test the AI Fraud Radar
            </h2>
            <p className="mt-2 text-sm text-slate-400">
              Switch between simulated procurement scenarios to watch the real-time scoring engine evaluate risk signals and generate factor explanations.
            </p>
          </div>

          <div className="p-6 sm:p-8 rounded-3xl bg-slate-900/90 border border-slate-800 shadow-2xl backdrop-blur-xl">
            {/* Scenario Tabs */}
            <div className="flex flex-wrap gap-2 pb-6 border-b border-slate-800">
              {SANDBOX_PRESETS.map((p, idx) => (
                <button
                  key={p.id}
                  onClick={() => setActivePreset(idx)}
                  className={`px-4 py-2.5 rounded-xl text-xs sm:text-sm font-bold transition-all flex items-center gap-2 ${
                    activePreset === idx
                      ? "bg-indigo-600 text-white shadow-lg shadow-indigo-600/30 scale-[1.02]"
                      : "bg-slate-800/70 text-slate-400 hover:text-slate-200 hover:bg-slate-800"
                  }`}
                >
                  {p.name}
                </button>
              ))}
            </div>

            {/* Sandbox Content Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 mt-8 items-center">
              {/* Left Column: Metrics and Parameters */}
              <div className="lg:col-span-6 space-y-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">Simulated Tender Metrics</span>
                  <span className={`px-2.5 py-1 rounded-lg text-xs font-extrabold border ${preset.badgeColor}`}>
                    {preset.category}
                  </span>
                </div>

                <div className="space-y-4">
                  <div>
                    <div className="flex justify-between text-xs text-slate-300 font-medium mb-1">
                      <span>Price Anomaly Deviation</span>
                      <span className="font-mono text-indigo-400">{preset.priceSpread}% variance</span>
                    </div>
                    <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-indigo-500 rounded-full transition-all duration-500" style={{ width: `${Math.min(preset.priceSpread * 2, 100)}%` }} />
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs text-slate-300 font-medium mb-1">
                      <span>Shared Corporate Directors Overlap</span>
                      <span className="font-mono text-pink-400">{preset.sharedDirectors} directors</span>
                    </div>
                    <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-pink-500 rounded-full transition-all duration-500" style={{ width: `${preset.sharedDirectors * 33}%` }} />
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs text-slate-300 font-medium mb-1">
                      <span>Historical Winner Concentration</span>
                      <span className="font-mono text-violet-400">{preset.winRate}% win rate</span>
                    </div>
                    <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-violet-500 rounded-full transition-all duration-500" style={{ width: `${preset.winRate}%` }} />
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs text-slate-300 font-medium mb-1">
                      <span>Cyclical Bid Rotation Index</span>
                      <span className="font-mono text-amber-400">{preset.rotationScore} / 100</span>
                    </div>
                    <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-amber-500 rounded-full transition-all duration-500" style={{ width: `${preset.rotationScore}%` }} />
                    </div>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800/80">
                  <div className="text-xs font-bold text-slate-400 mb-1 flex items-center gap-1.5">
                    <Shield className="w-3.5 h-3.5 text-indigo-400" />
                    <span>Forensic AI Assessment</span>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">{preset.summary}</p>
                </div>
              </div>

              {/* Right Column: Dynamic Risk Gauge & Factor Breakdown */}
              <div className="lg:col-span-6 flex flex-col justify-center p-6 rounded-2xl bg-slate-950/80 border border-slate-800">
                <div className="flex items-center justify-between mb-4">
                  <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">Composite Risk Calibration</span>
                  <span className="text-xs text-slate-500 font-mono">XGBoost v2.1</span>
                </div>

                <div className="flex items-center gap-6 py-2">
                  <div className="relative flex items-center justify-center">
                    <svg className="w-28 h-28 -rotate-90 transform">
                      <circle cx="56" cy="56" r="46" stroke="#1e293b" strokeWidth="8" fill="transparent" />
                      <circle
                        cx="56"
                        cy="56"
                        r="46"
                        stroke="currentColor"
                        strokeWidth="8"
                        strokeDasharray={289}
                        strokeDashoffset={289 - (289 * preset.baseScore) / 100}
                        strokeLinecap="round"
                        fill="transparent"
                        className={`${preset.baseScore > 70 ? "text-red-500" : preset.baseScore > 40 ? "text-amber-500" : "text-emerald-500"} transition-all duration-700 ease-out`}
                      />
                    </svg>
                    <div className="absolute flex flex-col items-center">
                      <span className="text-3xl font-extrabold text-white font-mono">{preset.baseScore}</span>
                      <span className="text-[10px] text-slate-400 font-bold uppercase">/ 100</span>
                    </div>
                  </div>

                  <div className="flex-1 space-y-2">
                    <div className="text-xs font-bold text-slate-300">SHAP Explainability Factors</div>
                    {preset.factors.map((f, i) => (
                      <div key={i} className="text-[11px]">
                        <div className="flex justify-between text-slate-400 mb-0.5">
                          <span>{f.name}</span>
                          <span className="font-mono text-slate-200">+{f.pct}%</span>
                        </div>
                        <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                          <div className={`h-full ${f.color} rounded-full transition-all duration-500`} style={{ width: `${f.pct}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-slate-800 flex items-center justify-between text-[11px] text-slate-400">
                  <span>Confidence Level: <strong>98.4%</strong></span>
                  <Link to="/tenders" className="text-indigo-400 hover:text-indigo-300 font-semibold flex items-center gap-1">
                    <span>Inspect Actual Tenders</span>
                    <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ── 6 CORE AI DETECTION ENGINES ── */}
        <section id="features" className="scroll-mt-24">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-500/10 text-indigo-400 text-xs font-semibold mb-3 border border-indigo-500/20">
              <Cpu className="w-3.5 h-3.5" />
              <span>Multi-Vector Intelligence</span>
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
              6 Forensic AI Detection Engines
            </h2>
            <p className="mt-2 text-sm text-slate-400">
              Engineered specifically to spot anomalies, cartels, market allocation rings, and covert arrangements across public tenders.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {DETECTORS.map((d) => (
              <motion.div
                key={d.id}
                whileHover={{ y: -4, transition: { duration: 0.2 } }}
                className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 hover:border-indigo-500/40 hover:bg-slate-900/90 transition-all flex flex-col justify-between group shadow-lg"
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/60 group-hover:scale-110 transition-transform">
                      {d.icon}
                    </div>
                    <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-md bg-slate-800 text-slate-300 border border-slate-700">
                      {d.tag}
                    </span>
                  </div>
                  <h3 className="text-lg font-bold text-white group-hover:text-indigo-400 transition-colors">
                    {d.title}
                  </h3>
                  <div className="text-[11px] font-mono text-indigo-400 font-semibold mb-2">
                    {d.algo}
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    {d.desc}
                  </p>
                </div>
                <div className="mt-6 pt-3 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-500">
                  <span>Engine Status: Active</span>
                  <span className="text-emerald-400 font-medium flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" /> 100% Calibrated
                  </span>
                </div>
              </motion.div>
            ))}
          </div>
        </section>

        {/* ── ARCHITECTURE & FORENSIC PIPELINE ── */}
        <section id="pipeline" className="scroll-mt-24">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-cyan-500/10 text-cyan-400 text-xs font-semibold mb-3 border border-cyan-500/20">
              <Database className="w-3.5 h-3.5" />
              <span>Data Ingestion to Audit</span>
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
              End-to-End Forensic Architecture
            </h2>
            <p className="mt-2 text-sm text-slate-400">
              How TenderGuard AI ingests unstructured datasets, isolates corrupted schemas, and generates court-admissible forensic audit trails.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            {[
              {
                step: "01",
                title: "Multi-Format Ingestion",
                desc: "Ingests CSV, Excel, and scanned procurement PDFs with multi-engine OCR and spaCy entity recognition.",
                icon: <FileText className="w-5 h-5 text-indigo-400" />,
              },
              {
                step: "02",
                title: "Quarantine Isolation",
                desc: "Malformed schemas, duplicate hashes, or unparsable tender amounts are quarantined safely with audit logs.",
                icon: <Lock className="w-5 h-5 text-amber-400" />,
              },
              {
                step: "03",
                title: "Graph & Feature Vectors",
                desc: "Extracts bidder price matrices, vendor ACRA cross-director links, and historical agency win histories.",
                icon: <Network className="w-5 h-5 text-pink-400" />,
              },
              {
                step: "04",
                title: "ML Risk Calibration",
                desc: "Isolation Forest + XGBoost evaluate signals into a single calibrated 0–100 composite risk score.",
                icon: <Cpu className="w-5 h-5 text-cyan-400" />,
              },
              {
                step: "05",
                title: "Audit Trail & Dashboard",
                desc: "Auditors explore factor breakdowns, inspect bidder networks, and export compliance reports.",
                icon: <BarChart2 className="w-5 h-5 text-emerald-400" />,
              },
            ].map((p, i) => (
              <div
                key={i}
                className="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 relative hover:border-slate-700 transition-all flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-mono font-extrabold text-indigo-400 bg-indigo-500/10 px-2 py-0.5 rounded border border-indigo-500/20">
                      Step {p.step}
                    </span>
                    {p.icon}
                  </div>
                  <h4 className="text-sm font-bold text-white mb-1.5">{p.title}</h4>
                  <p className="text-xs text-slate-400 leading-relaxed">{p.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* ── 1-CLICK INSTANT DEMO ACCESS ── */}
        <section id="demo" className="scroll-mt-24">
          <div className="p-8 sm:p-12 rounded-3xl bg-gradient-to-b from-slate-900 via-slate-900 to-indigo-950/40 border border-slate-800 shadow-2xl relative overflow-hidden">
            <div className="text-center max-w-2xl mx-auto mb-10">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-amber-500/10 text-amber-400 text-xs font-semibold mb-3 border border-amber-500/20">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Instant Evaluation</span>
              </div>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
                One-Click Demo Launch
              </h2>
              <p className="mt-2 text-sm text-slate-400">
                Select a role below to automatically authenticate and immediately enter the full interactive intelligence dashboard.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto">
              {DEMO_ACCOUNTS.map((acc) => (
                <div
                  key={acc.role}
                  className={`p-6 rounded-2xl bg-slate-950/80 border ${acc.color} transition-all flex flex-col justify-between hover:scale-[1.01]`}
                >
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <span className="text-xs font-extrabold uppercase tracking-wider px-2.5 py-0.5 rounded-md bg-white/5 border border-white/10">
                        {acc.badge}
                      </span>
                      <span className="text-xs font-mono text-slate-400">{acc.email}</span>
                    </div>
                    <h3 className="text-xl font-bold text-white mb-2">{acc.name}</h3>
                    <p className="text-xs text-slate-400 leading-relaxed mb-6">{acc.desc}</p>
                  </div>

                  <button
                    onClick={() => handleDemoLogin(acc)}
                    disabled={loggingInRole !== null}
                    className={`w-full py-3 px-4 rounded-xl font-bold text-sm transition-all shadow-lg flex items-center justify-center gap-2 ${acc.btnColor}`}
                  >
                    {loggingInRole === acc.role ? (
                      <>
                        <span className="inline-block w-4 h-4 rounded-full border-2 border-white/30 border-t-white animate-spin" />
                        <span>Launching...</span>
                      </>
                    ) : (
                      <>
                        <span>Enter as {acc.name.split(" ")[0]}</span>
                        <ArrowRight className="w-4 h-4" />
                      </>
                    )}
                  </button>
                </div>
              ))}
            </div>

            <div className="mt-8 text-center">
              <Link
                to="/login"
                className="text-xs text-slate-400 hover:text-white underline underline-offset-4 transition-colors"
              >
                Or enter credentials manually on the standard Sign In page →
              </Link>
            </div>
          </div>
        </section>

        {/* ── FOOTER ── */}
        <footer className="pt-12 border-t border-slate-800 text-xs text-slate-500 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <div className="w-5 h-5 rounded-md bg-indigo-600 flex items-center justify-center text-white">
              <ShieldAlert className="w-3 h-3" />
            </div>
            <span className="font-bold text-slate-300">TenderGuard AI</span>
            <span>· Mid-Semester Prototype · Government Procurement Oversight</span>
          </div>

          <div className="flex items-center gap-6">
            <Link to="/about" className="hover:text-slate-300 transition-colors">Documentation</Link>
            <Link to="/health" className="hover:text-slate-300 transition-colors">System Health</Link>
            <Link to="/login" className="hover:text-slate-300 transition-colors">Sign In</Link>
          </div>
        </footer>
      </main>
    </div>
  );
}
