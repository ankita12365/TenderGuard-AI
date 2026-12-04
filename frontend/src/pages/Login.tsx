import { useState, type FormEvent } from "react";
import { useNavigate, useLocation, Link } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { ShieldAlert, Eye, EyeOff, Shield, BarChart2, Search, Cpu, ArrowLeft } from "lucide-react";
import toast from "react-hot-toast";
import { useAuth } from "@/contexts/AuthContext";
import { fadeUp, staggerContainer, shakeVariant } from "@/lib/motion";

const BLOBS = [
  { id:1, w:360, h:360, x:"-5%",  y:"-10%", dur:20, delay:0,  from:"#6366f1", to:"#8b5cf6" },
  { id:2, w:280, h:280, x:"65%",  y:"5%",   dur:25, delay:3,  from:"#ec4899", to:"#8b5cf6" },
  { id:3, w:220, h:220, x:"10%",  y:"60%",  dur:18, delay:6,  from:"#0ea5e9", to:"#6366f1" },
  { id:4, w:200, h:200, x:"75%",  y:"65%",  dur:28, delay:2,  from:"#f59e0b", to:"#ec4899" },
];

const FEATURES = [
  { icon: <Cpu size={16} />,       text: "AI-powered fraud detection" },
  { icon: <BarChart2 size={16} />, text: "Risk scoring & analytics" },
  { icon: <Search size={16} />,    text: "Bid collusion pattern analysis" },
  { icon: <Shield size={16} />,    text: "Forensic audit reports" },
];

const DEMO_ROLES = [
  {
    role: "admin"   as const,
    label: "Admin",
    desc: "Full access · Upload data · Manage users",
    email: "admin@tenderguard.gov",
    pass: "admin123",
    color: "border-indigo-500/60 hover:border-indigo-400 hover:bg-indigo-900/30",
    badge: "bg-indigo-900/60 text-indigo-300 border-indigo-700",
  },
  {
    role: "auditor" as const,
    label: "Auditor",
    desc: "Review queue · Risk trends · Read-only",
    email: "auditor@tenderguard.gov",
    pass: "audit123",
    color: "border-violet-500/60 hover:border-violet-400 hover:bg-violet-900/30",
    badge: "bg-violet-900/60 text-violet-300 border-violet-700",
  },
];

export default function Login() {
  const { login } = useAuth();
  const navigate   = useNavigate();
  const location   = useLocation();

  const [email,    setEmail]    = useState("");
  const [password, setPassword] = useState("");
  const [showPw,   setShowPw]   = useState(false);
  const [error,    setError]    = useState<string | null>(null);
  const [loading,  setLoading]  = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(email, password);
      toast.success("Welcome to TenderGuard AI!");
      const destination = (location.state as any)?.from?.pathname || "/dashboard";
      navigate(destination === "/" ? "/dashboard" : destination, { replace: true });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed. Check credentials.");
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (role: typeof DEMO_ROLES[0]) => {
    setEmail(role.email);
    setPassword(role.pass);
    setError(null);
  };

  return (
    <div
      className="min-h-screen flex flex-col lg:flex-row overflow-hidden relative"
      style={{ background: "linear-gradient(135deg, #080618 0%, #1a0933 40%, #0c1a3a 100%)" }}
    >
      {/* Floating blobs */}
      {BLOBS.map(b => (
        <motion.div
          key={b.id}
          className="absolute rounded-full pointer-events-none"
          style={{
            width: b.w, height: b.h, left: b.x, top: b.y,
            background: `radial-gradient(circle, ${b.from}44, ${b.to}18)`,
            filter: "blur(60px)",
          }}
          animate={{ x:[0,40,-30,0], y:[0,-40,30,0], scale:[1,1.15,0.9,1] }}
          transition={{ repeat: Infinity, duration: b.dur, delay: b.delay, ease: "easeInOut" }}
        />
      ))}

      {/* ── Left side — branding ─── */}
      <div className="hidden lg:flex lg:flex-1 flex-col justify-between p-12 relative z-10">
        <div>
          <motion.div
            initial={{ opacity: 0, x: -30 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.6 }}
            className="flex items-center justify-between mb-12"
          >
            <Link to="/" className="flex items-center gap-3 group">
              <motion.div
                className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center shadow-lg group-hover:scale-105 transition-transform"
                animate={{ rotate: [0, 5, -5, 0] }}
                transition={{ repeat: Infinity, duration: 5, ease: "easeInOut" }}
              >
                <ShieldAlert size={22} className="text-white" />
              </motion.div>
              <span className="text-white font-extrabold text-lg group-hover:text-indigo-300 transition-colors">TenderGuard AI</span>
            </Link>

            <Link
              to="/"
              className="inline-flex items-center gap-1.5 text-xs text-indigo-300/80 hover:text-white px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 transition-colors"
            >
              <ArrowLeft size={13} />
              <span>Back to Home</span>
            </Link>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2, duration: 0.7 }}
            className="text-4xl font-extrabold text-white leading-tight mb-4"
          >
            Government Procurement<br />
            <span
              className="text-transparent bg-clip-text"
              style={{
                background: "linear-gradient(90deg, #818cf8, #c084fc, #f472b6)",
                WebkitBackgroundClip: "text",
                WebkitTextFillColor: "transparent",
              }}
            >
              Fraud Detection System
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.35, duration: 0.5 }}
            className="text-white/50 text-sm leading-relaxed max-w-sm"
          >
            An AI-powered platform to detect corruption, bid rigging, and collusion
            in government tender procurement processes.
          </motion.p>

          <motion.div
            className="mt-8 space-y-3"
            variants={staggerContainer}
            initial="hidden"
            animate="visible"
          >
            {FEATURES.map((f, i) => (
              <motion.div
                key={f.text}
                variants={fadeUp}
                custom={i}
                className="flex items-center gap-3 text-white/60 text-sm"
                whileHover={{ x: 6, color: "rgba(255,255,255,0.9)", transition: { duration: 0.15 } }}
              >
                <motion.span
                  className="text-indigo-400"
                  whileHover={{ scale: 1.2, rotate: 10 }}
                >
                  {f.icon}
                </motion.span>
                {f.text}
              </motion.div>
            ))}
          </motion.div>
        </div>

        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1 }}
          className="text-white/20 text-xs"
        >
          College Project · Mid-Semester Prototype
        </motion.p>
      </div>

      {/* ── Right side — login form ─── */}
      <div className="flex-1 lg:max-w-md flex items-center justify-center p-6 lg:p-12 relative z-10">
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="w-full max-w-md"
        >
          {/* Mobile logo */}
          <motion.div variants={fadeUp} className="flex lg:hidden flex-col items-center mb-8">
            <motion.div
              className="w-14 h-14 rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center mb-3"
              animate={{ rotate: [0, 5, -5, 0] }}
              transition={{ repeat: Infinity, duration: 5 }}
            >
              <ShieldAlert size={28} className="text-white" />
            </motion.div>
            <h1 className="text-xl font-extrabold text-white">TenderGuard AI</h1>
            <p className="text-white/40 text-xs mt-1 text-center">Government Tender Fraud Detection</p>
          </motion.div>

          {/* Login card */}
          <motion.div
            variants={fadeUp}
            className="rounded-2xl p-7"
            style={{
              background: "rgba(255,255,255,0.05)",
              border: "1px solid rgba(255,255,255,0.1)",
              backdropFilter: "blur(24px)",
              boxShadow: "0 24px 64px rgba(0,0,0,0.4)",
            }}
          >
            <h2 className="text-base font-bold text-white mb-0.5">Sign in to your account</h2>
            <p className="text-xs text-white/40 mb-6">Use the demo credentials below to explore the system</p>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="label text-white/50">Email address</label>
                <input
                  id="login-email"
                  type="email" autoComplete="email" required
                  value={email} onChange={e => setEmail(e.target.value)}
                  className="input bg-white/5 border-white/10 text-white placeholder-white/20 focus:border-indigo-500"
                  placeholder="you@tenderguard.gov"
                />
              </div>

              <div>
                <label className="label text-white/50">Password</label>
                <div className="relative">
                  <input
                    id="login-password"
                    type={showPw ? "text" : "password"}
                    autoComplete="current-password" required
                    value={password} onChange={e => setPassword(e.target.value)}
                    className="input bg-white/5 border-white/10 text-white placeholder-white/20 focus:border-indigo-500 pr-10"
                    placeholder="••••••••"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw(s => !s)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-white/30 hover:text-white/70 transition-colors"
                    tabIndex={-1}
                  >
                    {showPw ? <EyeOff size={15} /> : <Eye size={15} />}
                  </button>
                </div>
              </div>

              <AnimatePresence>
                {error && (
                  <motion.div
                    key="error"
                    variants={shakeVariant}
                    initial="hidden"
                    animate="visible"
                    exit={{ opacity: 0, y: -4 }}
                    className="rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2.5 text-sm text-red-300"
                  >
                    {error}
                  </motion.div>
                )}
              </AnimatePresence>

              <motion.button
                id="login-submit"
                type="submit"
                disabled={loading}
                whileHover={{ scale: 1.02, boxShadow: "0 6px 24px rgba(99,102,241,0.5)" }}
                whileTap={{ scale: 0.97 }}
                className="relative w-full flex items-center justify-center gap-2 py-2.5 mt-1 rounded-xl text-sm font-bold text-white overflow-hidden disabled:opacity-50"
                style={{ background: "linear-gradient(135deg, #6366f1, #8b5cf6)" }}
              >
                <motion.div
                  className="absolute inset-0 bg-white/10"
                  initial={{ x: "-100%" }}
                  whileHover={{ x: "100%" }}
                  transition={{ duration: 0.4 }}
                />
                {loading ? (
                  <>
                    <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white relative z-10" />
                    <span className="relative z-10">Signing in…</span>
                  </>
                ) : <span className="relative z-10">Sign in →</span>}
              </motion.button>
            </form>

            {/* Demo credentials */}
            <div className="mt-6">
              <p className="text-[11px] font-bold text-white/30 uppercase tracking-widest mb-2.5 text-center">
                🔑 Demo Accounts — Click to Fill
              </p>
              <div className="grid grid-cols-2 gap-2">
                {DEMO_ROLES.map((r, i) => (
                  <motion.button
                    key={r.role}
                    id={`demo-${r.role}`}
                    type="button"
                    onClick={() => fillDemo(r)}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.4 + i * 0.1 }}
                    whileHover={{ scale: 1.03, y: -2 }}
                    whileTap={{ scale: 0.97 }}
                    className={`text-left px-3 py-2.5 rounded-xl bg-white/5 border transition-all ${r.color}`}
                  >
                    <div className="flex items-center gap-1.5 mb-1">
                      <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${r.badge}`}>
                        {r.label}
                      </span>
                    </div>
                    <p className="text-[10px] text-white/40 leading-relaxed">{r.desc}</p>
                    <p className="text-[10px] text-white/25 font-mono mt-1 truncate">{r.email}</p>
                  </motion.button>
                ))}
              </div>
            </div>
          </motion.div>

          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.8 }}
            className="mt-5 text-center text-[11px] text-white/20"
          >
            TenderGuard AI · College Project Demo · For evaluation purposes only
          </motion.p>
        </motion.div>
      </div>
    </div>
  );
}
