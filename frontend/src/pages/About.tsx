/**
 * About Page — explains the TenderGuard AI project.
 */
import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import {
  ShieldAlert, Upload, Cpu, BarChart2, ArrowRight,
  Users, FileText, Database,
} from "lucide-react";
import { staggerContainer, fadeUp, inViewFadeUp, flipIn } from "@/lib/motion";

const HOW_IT_WORKS = [
  {
    step: "01",
    icon: <Upload size={22} className="text-indigo-500" />,
    title: "Upload & Ingestion Pipeline",
    desc: "Admin uploads tenders, bids, and vendor records via CSV, Excel, or PDF. The system runs schema validation, duplicate detection, and quarantine isolation.",
    link: "/upload", linkLabel: "Go to Data Upload →",
    color: "border-indigo-500/30", bg: "rgba(99,102,241,0.06)", glow: "rgba(99,102,241,0.15)",
  },
  {
    step: "02",
    icon: <Cpu size={22} className="text-violet-500" />,
    title: "AI & ML Fraud Detectors",
    desc: "6 distinct fraud detectors evaluate bids for price anomaly (Isolation Forest), repeated winner concentration, corporate relationship networks, bid rotation, cover bidding, and complementary bidding.",
    link: "/tenders", linkLabel: "Inspect Tenders →",
    color: "border-violet-500/30", bg: "rgba(139,92,246,0.06)", glow: "rgba(139,92,246,0.15)",
  },
  {
    step: "03",
    icon: <BarChart2 size={22} className="text-amber-500" />,
    title: "Composite Scoring & SHAP",
    desc: "A trained XGBoost classifier aggregates all 6 detector signals into a calibrated 0–100 risk score with category labels (Low, Medium, High, Critical) and per-factor explainability.",
    link: "/dashboard", linkLabel: "Open Dashboard →",
    color: "border-amber-500/30", bg: "rgba(245,158,11,0.06)", glow: "rgba(245,158,11,0.15)",
  },
  {
    step: "04",
    icon: <Users size={22} className="text-emerald-500" />,
    title: "Vendor Network Registry",
    desc: "Inspect vendor profiles, win/loss history, co-bidding patterns, and detected corporate relationships (shared directors, registered addresses) to uncover bid-rigging rings.",
    link: "/vendors", linkLabel: "Browse Vendors →",
    color: "border-emerald-500/30", bg: "rgba(16,185,129,0.06)", glow: "rgba(16,185,129,0.15)",
  },
];

const CORE_MODULES = [
  { icon: <BarChart2 size={20} className="text-blue-500" />, title: "Intelligence Dashboard", desc: "Executive KPI overview, risk distribution chart, department-wise risk comparison, and quick batch-scoring triggers.", link: "/dashboard", color: "border-blue-500/30 bg-blue-500/5" },
  { icon: <FileText size={20} className="text-emerald-500" />, title: "Tenders & Detailed Risk Analysis", desc: "Browse filtered procurement notices, inspect bid rosters, view factor breakdown bars and plain-English risk summaries.", link: "/tenders", color: "border-emerald-500/30 bg-emerald-500/5" },
  { icon: <Users size={20} className="text-amber-500" />, title: "Vendor Network & Profiles", desc: "Track company incorporation dates, registration numbers, director networks, and overlapping corporate ties.", link: "/vendors", color: "border-amber-500/30 bg-amber-500/5" },
  { icon: <Database size={20} className="text-purple-500" />, title: "System & Database Health", desc: "Real-time probe monitoring database responsiveness (PostgreSQL 16) and backend FastAPI microservice health.", link: "/health", color: "border-purple-500/30 bg-purple-500/5" },
];

const TECH_STACK = [
  { layer: "Frontend",       tech: "React 18 + TypeScript + Vite",               detail: "Tailwind CSS, Framer Motion animations, Recharts, Lucide Icons" },
  { layer: "Backend",        tech: "FastAPI (Python 3.11)",                       detail: "SQLAlchemy 2.0 ORM, Pydantic schemas, Alembic database migrations" },
  { layer: "Database",       tech: "PostgreSQL 16",                               detail: "Relational storage for tenders, bids, vendors, relationships, risk assessments, quarantine" },
  { layer: "Machine Learning",tech: "XGBoost + Isolation Forest + Heuristics",   detail: "6 detectors (price anomaly, repeated winner, vendor network, bid rotation, cover bidding, complementary bidding)" },
  { layer: "NLP & OCR",      tech: "spaCy + PyMuPDF + Tesseract",                detail: "Automated named-entity extraction and multi-engine PDF parsing" },
  { layer: "DevOps & Infra", tech: "Docker Compose",                              detail: "Hardened 3-container stack: tenderguard_db, tenderguard_backend, tenderguard_frontend" },
];

export default function About() {
  return (
    <div className="space-y-10 max-w-4xl">
      {/* Hero */}
      <motion.div {...inViewFadeUp}>
        <div className="flex items-center gap-3 mb-3">
          <motion.div
            className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center"
            animate={{ rotate: [0, 5, -5, 0] }}
            transition={{ repeat: Infinity, duration: 6, ease: "easeInOut" }}
          >
            <ShieldAlert size={20} className="text-white" />
          </motion.div>
          <div>
            <h1 className="page-title">About TenderGuard AI</h1>
            <p className="text-xs text-indigo-600 dark:text-indigo-400 font-semibold">Government Tender Intelligence &amp; Fraud Detection System</p>
          </div>
        </div>
        <p className="text-sm text-surface-600 dark:text-navy-300 leading-relaxed max-w-2xl">
          TenderGuard AI is an automated audit and intelligence platform engineered to detect <strong>bid rigging, market allocation, and vendor collusion</strong> in
          public procurement processes using statistical anomaly detectors, graph relationship analysis, and machine learning.
        </p>
      </motion.div>

      {/* Problem Statement */}
      <motion.div {...inViewFadeUp} className="card-elevated p-5">
        <h2 className="text-sm font-bold text-surface-800 dark:text-navy-100 mb-2 flex items-center gap-2">
          <FileText size={16} className="text-indigo-500" /> Problem Statement
        </h2>
        <p className="text-sm text-surface-600 dark:text-navy-300 leading-relaxed">
          Public sector procurement represents 12–15% of global GDP. Millions in taxpayer funds are lost annually to corrupt bidding cartels,
          cover bidding, and rotating contracts among collusive vendors. Traditional post-award manual audits take months and miss subtle statistical
          patterns. TenderGuard AI automates early detection by processing structured datasets and PDFs, flagging high-risk tenders with explainable AI scores.
        </p>
      </motion.div>

      {/* How it works */}
      <div>
        <motion.h2 {...inViewFadeUp} className="text-sm font-bold text-surface-800 dark:text-navy-100 mb-4 uppercase tracking-wider">
          How the System Works — Step by Step
        </motion.h2>
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.1 }}
          className="grid grid-cols-1 md:grid-cols-2 gap-4"
        >
          {HOW_IT_WORKS.map((s, i) => (
            <motion.div
              key={s.step}
              variants={flipIn}
              custom={i}
              whileHover={{ y: -6, boxShadow: `0 16px 40px ${s.glow}`, transition: { duration: 0.2 } }}
              className="p-5 rounded-2xl border space-y-3 cursor-default"
              style={{ background: s.bg, borderColor: s.color.replace("border-", "") }}
            >
              <div className="flex items-center gap-3">
                <span className="text-2xl font-black font-data text-surface-300 dark:text-navy-600">{s.step}</span>
                <motion.div
                  className="p-2 rounded-xl bg-white/70 dark:bg-navy-900/50"
                  whileHover={{ rotate: 15, scale: 1.15 }}
                >
                  {s.icon}
                </motion.div>
                <h3 className="text-sm font-bold text-surface-800 dark:text-navy-100">{s.title}</h3>
              </div>
              <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed">{s.desc}</p>
              <Link to={s.link} className="text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:text-indigo-500 flex items-center gap-1 group">
                {s.linkLabel}
                <motion.span
                  className="inline-block"
                  animate={{ x: [0, 3, 0] }}
                  transition={{ repeat: Infinity, duration: 1.5, ease: "easeInOut" }}
                >
                  <ArrowRight size={12} />
                </motion.span>
              </Link>
            </motion.div>
          ))}
        </motion.div>
      </div>

      {/* Core Modules */}
      <div>
        <motion.h2 {...inViewFadeUp} className="text-sm font-bold text-surface-800 dark:text-navy-100 mb-4 uppercase tracking-wider">
          Core System Modules
        </motion.h2>
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true }}
          className="grid grid-cols-1 md:grid-cols-2 gap-3"
        >
          {CORE_MODULES.map((p, i) => (
            <motion.div key={p.title} variants={fadeUp} custom={i}>
              <Link
                to={p.link}
                className={`p-4 rounded-xl border ${p.color} flex items-start gap-3 transition-all group block`}
              >
                <motion.div
                  className="p-2 rounded-lg bg-white/70 dark:bg-navy-900/50 flex-shrink-0"
                  whileHover={{ scale: 1.15, rotate: 8 }}
                >
                  {p.icon}
                </motion.div>
                <div>
                  <h3 className="text-xs font-bold text-surface-800 dark:text-navy-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors">
                    {p.title}
                  </h3>
                  <p className="text-[11px] text-surface-500 dark:text-navy-400 mt-0.5 leading-relaxed">{p.desc}</p>
                </div>
              </Link>
            </motion.div>
          ))}
        </motion.div>
      </div>

      {/* Tech Stack */}
      <div>
        <motion.h2 {...inViewFadeUp} className="text-sm font-bold text-surface-800 dark:text-navy-100 mb-4 uppercase tracking-wider">
          Technology Stack
        </motion.h2>
        <motion.div
          {...inViewFadeUp}
          className="card-elevated overflow-hidden"
        >
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-surface-50 dark:bg-navy-800/60 border-b border-surface-200 dark:border-navy-700">
                <th className="p-3 text-left font-bold text-surface-600 dark:text-navy-300 uppercase tracking-wider">Layer</th>
                <th className="p-3 text-left font-bold text-surface-600 dark:text-navy-300 uppercase tracking-wider">Technology</th>
                <th className="p-3 text-left font-bold text-surface-600 dark:text-navy-300 uppercase tracking-wider">Details</th>
              </tr>
            </thead>
            <motion.tbody
              variants={staggerContainer}
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              className="divide-y divide-surface-100 dark:divide-navy-800"
            >
              {TECH_STACK.map((t, i) => (
                <motion.tr
                  key={t.layer}
                  variants={fadeUp}
                  custom={i}
                  whileHover={{ backgroundColor: "rgba(99,102,241,0.04)" }}
                  className="transition-colors"
                >
                  <td className="p-3 font-bold text-indigo-600 dark:text-indigo-400">{t.layer}</td>
                  <td className="p-3 font-semibold text-surface-800 dark:text-navy-100">{t.tech}</td>
                  <td className="p-3 text-surface-500 dark:text-navy-400">{t.detail}</td>
                </motion.tr>
              ))}
            </motion.tbody>
          </table>
        </motion.div>
      </div>

      {/* Methodology, Limitations & Dataset Attribution */}
      <motion.div {...inViewFadeUp} className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card-elevated p-5 space-y-2">
          <h2 className="text-xs font-bold text-indigo-600 dark:text-indigo-400 uppercase tracking-wider">
            Methodology
          </h2>
          <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed">
            Combines supervised XGBoost probability calibration, Isolation Forest + MAD price outlier checks,
            TF-IDF cosine document similarity, HHI market concentration, BOQ item variance, and bipartite graph network metrics.
            Missing inputs report <span className="font-mono">insufficient_data</span> rather than zero risk.
          </p>
        </div>

        <div className="card-elevated p-5 space-y-2">
          <h2 className="text-xs font-bold text-amber-600 dark:text-amber-400 uppercase tracking-wider">
            Limitations &amp; Safeguards
          </h2>
          <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed">
            Automated scores and flagged values indicate audit triage priority—never conclusive proof of corruption.
            Datasets lacking company beneficial ownership or director records cannot establish corporate relationships,
            and cyclical wins in small niches require qualitative procurement verification.
          </p>
        </div>

        <div className="card-elevated p-5 space-y-2">
          <h2 className="text-xs font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider">
            Dataset Attribution
          </h2>
          <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed">
            Trained and calibrated against public government procurement records (GeBIZ corpus) with strictly separated
            controlled synthetic stress tests (10 demonstration workbooks and a 300-scenario edge-case benchmark suite)
            never mixed into real-world validation splits.
          </p>
        </div>
      </motion.div>

      {/* Quick Actions */}
      <motion.div
        {...inViewFadeUp}
        className="p-5 rounded-2xl text-white space-y-3 relative overflow-hidden"
        style={{ background: "linear-gradient(135deg, #6366f1, #8b5cf6, #ec4899)" }}
      >
        <motion.div
          className="absolute inset-0 pointer-events-none"
          animate={{ backgroundPosition: ["0% 50%", "100% 50%", "0% 50%"] }}
          transition={{ repeat: Infinity, duration: 8, ease: "linear" }}
          style={{
            background: "linear-gradient(90deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.05) 50%, rgba(255,255,255,0) 100%)",
            backgroundSize: "200% 100%",
          }}
        />
        <h2 className="font-bold text-sm relative z-10">Quick Navigation</h2>
        <div className="flex flex-wrap gap-2 relative z-10">
          {[
            { to: "/",        label: "Dashboard" },
            { to: "/tenders", label: "Browse Tenders" },
            { to: "/vendors", label: "Vendor Registry" },
            { to: "/upload",  label: "Data Upload (Admin)" },
            { to: "/health",  label: "System & DB Health" },
          ].map((a, i) => (
            <motion.div
              key={a.to}
              initial={{ opacity: 0, scale: 0.8 }}
              whileInView={{ opacity: 1, scale: 1 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.07, type: "spring", stiffness: 260 }}
              whileHover={{ scale: 1.08, y: -2 }}
            >
              <Link
                to={a.to}
                className="px-3 py-1.5 rounded-lg bg-white/20 hover:bg-white/30 text-xs font-bold transition-colors border border-white/20 block"
              >
                {a.label}
              </Link>
            </motion.div>
          ))}
        </div>
      </motion.div>
    </div>
  );
}
