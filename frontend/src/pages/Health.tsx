import { useEffect, useRef, useState, useCallback } from "react";
import { motion, AnimatePresence, useSpring, useMotionValue, useTransform } from "framer-motion";
import {
  RefreshCw, Wifi, Database, Activity, Zap, Shield,
  CheckCircle2, AlertTriangle, Loader2, Server, Globe, Lock, Cpu
} from "lucide-react";
import { fetchHealth, fetchDbHealth, fetchModelHealth } from "@/services/api";

interface ServiceStatus {
  name: string;
  key: string;
  status: "ok" | "degraded" | "checking";
  latency: number;
  description: string;
  detail?: string;
}

/* ─── Floating blobs ─── */
const BLOBS = [
  { id:1, w:400, h:400, x:"-10%", y:"-10%", dur:20, delay:0,  from:"#6366f1", to:"#8b5cf6" },
  { id:2, w:300, h:300, x:"70%",  y:"5%",   dur:25, delay:4,  from:"#ec4899", to:"#8b5cf6" },
  { id:3, w:250, h:250, x:"15%",  y:"60%",  dur:18, delay:7,  from:"#0ea5e9", to:"#6366f1" },
  { id:4, w:220, h:220, x:"75%",  y:"65%",  dur:28, delay:2,  from:"#f59e0b", to:"#ec4899" },
  { id:5, w:160, h:160, x:"45%",  y:"35%",  dur:15, delay:9,  from:"#10b981", to:"#0ea5e9" },
  { id:6, w:130, h:130, x:"30%",  y:"20%",  dur:22, delay:11, from:"#f472b6", to:"#818cf8" },
];

/* ─── Orbiting particle ring around card icon ─── */
function OrbitRing({ color, active }: { color: string; active: boolean }) {
  if (!active) return null;
  return (
    <>
      {[0, 1, 2].map((idx) => (
        <motion.span
          key={idx}
          className="absolute inset-0 rounded-2xl border"
          style={{ borderColor: color + "88" }}
          animate={{ scale: [1, 1.4 + idx * 0.25, 1], opacity: [0.7, 0, 0.7] }}
          transition={{ repeat: Infinity, duration: 2 + idx * 0.6, delay: idx * 0.4, ease: "easeInOut" }}
        />
      ))}
    </>
  );
}

/* ─── Orbiting dot ─── */
function OrbitDot({ color }: { color: string }) {
  return (
    <motion.div
      className="absolute w-2 h-2 rounded-full"
      style={{ background: color, top: "50%", left: "50%", originX: "0px", originY: "0px" }}
      animate={{ rotate: [0, 360] }}
      transition={{ repeat: Infinity, duration: 3, ease: "linear" }}
    >
      <span
        className="block w-2 h-2 rounded-full"
        style={{ background: color, transform: "translate(28px, -4px)", boxShadow: `0 0 6px ${color}` }}
      />
    </motion.div>
  );
}

/* ─── Animated latency bar with number count ─── */
function LatencyBar({ latency, max = 500 }: { latency: number; max?: number }) {
  const pct = Math.min((latency / max) * 100, 100);
  const color = pct < 30 ? "#10b981" : pct < 70 ? "#f59e0b" : "#ef4444";
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    let frame: number;
    let start: number | null = null;
    const duration = 900;
    const animate = (ts: number) => {
      if (!start) start = ts;
      const p = Math.min((ts - start) / duration, 1);
      setDisplay(Math.round(p * latency));
      if (p < 1) frame = requestAnimationFrame(animate);
    };
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [latency]);

  return (
    <div className="mt-2 space-y-1">
      <div className="w-full h-1.5 rounded-full bg-white/10 overflow-hidden">
        <motion.div
          className="h-full rounded-full"
          style={{ background: `linear-gradient(90deg, ${color}88, ${color})` }}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.9, ease: "easeOut" }}
        />
      </div>
      <p className="text-xs font-mono" style={{ color: color + "cc" }}>
        {display} ms
      </p>
    </div>
  );
}

/* ─── Live session uptime ─── */
function UptimeCounter() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, []);
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  const fmt = (n: number) => String(n).padStart(2, "0");
  return (
    <motion.span
      key={seconds}
      className="font-mono text-xs text-purple-300 tracking-widest"
      animate={{ opacity: [0.6, 1, 0.6] }}
      transition={{ duration: 1 }}
    >
      {fmt(h)}:{fmt(m)}:{fmt(s)}
    </motion.span>
  );
}

/* ─── Scan line ─── */
function ScanLine({ active }: { active: boolean }) {
  if (!active) return null;
  return (
    <motion.div
      className="absolute left-0 right-0 h-0.5 bg-gradient-to-r from-transparent via-purple-400 to-transparent pointer-events-none z-10"
      animate={{ top: ["0%", "100%"] }}
      transition={{ repeat: Infinity, duration: 1.8, ease: "linear" }}
    />
  );
}

/* ─── Floating particle dots on background ─── */
function Particles() {
  const dots = Array.from({ length: 30 }, (_, i) => ({
    id: i,
    x: Math.random() * 100,
    y: Math.random() * 100,
    size: Math.random() * 3 + 1,
    dur: Math.random() * 10 + 8,
    delay: Math.random() * 5,
  }));
  return (
    <>
      {dots.map((d) => (
        <motion.div
          key={d.id}
          className="absolute rounded-full bg-white/10 pointer-events-none"
          style={{ width: d.size, height: d.size, left: `${d.x}%`, top: `${d.y}%` }}
          animate={{ y: [-10, 10, -10], opacity: [0.05, 0.3, 0.05] }}
          transition={{ repeat: Infinity, duration: d.dur, delay: d.delay, ease: "easeInOut" }}
        />
      ))}
    </>
  );
}

/* ─── Grid lines ─── */
function GridLines() {
  return (
    <div
      className="absolute inset-0 pointer-events-none opacity-5"
      style={{
        backgroundImage:
          "linear-gradient(rgba(129,140,248,0.3) 1px, transparent 1px), linear-gradient(90deg, rgba(129,140,248,0.3) 1px, transparent 1px)",
        backgroundSize: "60px 60px",
      }}
    />
  );
}

/* ─── Cursor glow that follows mouse ─── */
function CursorGlow() {
  const x = useMotionValue(-200);
  const y = useMotionValue(-200);
  const springX = useSpring(x, { stiffness: 80, damping: 20 });
  const springY = useSpring(y, { stiffness: 80, damping: 20 });

  useEffect(() => {
    const move = (e: MouseEvent) => { x.set(e.clientX); y.set(e.clientY); };
    window.addEventListener("mousemove", move);
    return () => window.removeEventListener("mousemove", move);
  }, [x, y]);

  return (
    <motion.div
      className="fixed pointer-events-none z-50 rounded-full"
      style={{
        width: 400,
        height: 400,
        background: "radial-gradient(circle, rgba(139,92,246,0.12) 0%, transparent 70%)",
        x: useTransform(springX, (v) => v - 200),
        y: useTransform(springY, (v) => v - 200),
      }}
    />
  );
}

/* ─── Typing text effect ─── */
function TypingText({ text }: { text: string }) {
  const [displayed, setDisplayed] = useState("");
  useEffect(() => {
    setDisplayed("");
    let i = 0;
    const t = setInterval(() => {
      setDisplayed(text.slice(0, ++i));
      if (i >= text.length) clearInterval(t);
    }, 35);
    return () => clearInterval(t);
  }, [text]);
  return (
    <span>
      {displayed}
      <motion.span animate={{ opacity: [1, 0, 1] }} transition={{ repeat: Infinity, duration: 0.8 }}>
        |
      </motion.span>
    </span>
  );
}

/* ─── Stat mini card ─── */
function StatCard({ icon, label, value, color, delay }: { icon: React.ReactNode; label: string; value: string; color: string; delay: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay, duration: 0.5 }}
      whileHover={{ scale: 1.06, y: -4 }}
      className="flex-1 rounded-xl p-3 text-center"
      style={{ background: "rgba(255,255,255,0.04)", border: `1px solid ${color}33`, backdropFilter: "blur(12px)" }}
    >
      <div className="flex justify-center mb-1" style={{ color }}>{icon}</div>
      <p className="text-xs text-white/30 uppercase tracking-wider">{label}</p>
      <p className="text-sm font-bold mt-0.5" style={{ color }}>{value}</p>
    </motion.div>
  );
}

/* ══════════════════════════════════════════════ */
export default function Health() {
  const [services, setServices] = useState<ServiceStatus[]>([
    { key: "api",    name: "API Service",          status: "checking", latency: 0, description: "Core REST backend · TenderGuard AI" },
    { key: "db",     name: "Database",             status: "checking", latency: 0, description: "PostgreSQL · persistent storage" },
    { key: "models", name: "ML & NLP Models",      status: "checking", latency: 0, description: "XGBoost, Isolation Forest & spaCy/TF-IDF" },
  ]);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [checking, setChecking] = useState(false);
  const [checkCount, setCheckCount] = useState(0);
  const fnsRef = useRef([fetchHealth, fetchDbHealth, fetchModelHealth] as const);

  const check = useCallback(async () => {
    setChecking(true);
    setServices((s) => s.map((x) => ({ ...x, status: "checking" as const })));
    const snap = [
      { key: "api",    name: "API Service",     latency: 0, description: "Core REST backend · TenderGuard AI" },
      { key: "db",     name: "Database",        latency: 0, description: "PostgreSQL · persistent storage" },
      { key: "models", name: "ML & NLP Models", latency: 0, description: "XGBoost, Isolation Forest & spaCy/TF-IDF" },
    ];
    const results: ServiceStatus[] = [];
    for (const [i, fn] of fnsRef.current.entries()) {
      const t0 = performance.now();
      try {
        const r: any = await fn();
        const detail =
          snap[i].key === "models" && "model_version" in r
            ? `Model ${r.model_version} · ${r.feature_count} features · XGBoost: ${r.xgboost_loaded ? "loaded" : "missing"} · NLP: ${r.nlp_service_ready ? "ready" : "offline"}`
            : snap[i].key === "db" && "database" in r
              ? `Database: ${r.database}`
              : undefined;
        results.push({ ...snap[i], status: r.status === "ok" ? "ok" : "degraded", latency: Math.round(performance.now() - t0), detail });
      } catch {
        results.push({ ...snap[i], status: "degraded", latency: Math.round(performance.now() - t0) });
      }
    }
    setServices(results);
    setLastChecked(new Date());
    setChecking(false);
    setCheckCount((c) => c + 1);
  }, []);

  useEffect(() => { check(); }, []);

  const allOk = services.every((s) => s.status === "ok");
  const avgLatency = services.filter(s => s.status === "ok").reduce((a, s) => a + s.latency, 0) / Math.max(services.filter(s => s.status === "ok").length, 1);

  return (
    <div
      className="relative min-h-screen w-full flex flex-col items-center justify-start pt-8 pb-20 px-4 overflow-hidden"
      style={{ background: "linear-gradient(135deg, #080618 0%, #1a0933 40%, #0c1a3a 100%)" }}
    >
      <CursorGlow />
      <GridLines />
      <Particles />

      {/* Animated gradient blobs */}
      {BLOBS.map((b) => (
        <motion.div
          key={b.id}
          className="absolute rounded-full pointer-events-none"
          style={{
            width: b.w, height: b.h, left: b.x, top: b.y,
            background: `radial-gradient(circle, ${b.from}50, ${b.to}20)`,
            filter: "blur(70px)",
          }}
          animate={{ x: [0, 50, -40, 0], y: [0, -50, 40, 0], scale: [1, 1.2, 0.85, 1] }}
          transition={{ repeat: Infinity, duration: b.dur, delay: b.delay, ease: "easeInOut" }}
        />
      ))}

      {/* Top shimmer bar */}
      <motion.div
        className="fixed top-0 left-0 right-0 h-0.5 z-50"
        style={{ background: "linear-gradient(90deg, transparent, #818cf8, #c084fc, #f472b6, transparent)" }}
        animate={{ backgroundPosition: ["0% 0%", "200% 0%"] }}
        transition={{ repeat: Infinity, duration: 3, ease: "linear" }}
      />

      <div className="relative z-10 w-full max-w-xl space-y-7">

        {/* ── Header ── */}
        <motion.div
          initial={{ opacity: 0, y: -40 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
          className="text-center space-y-3"
        >
          <div className="flex items-center justify-center gap-3">
            <motion.div
              animate={{ rotate: [0, 360] }}
              transition={{ repeat: Infinity, duration: 8, ease: "linear" }}
            >
              <Shield size={30} className="text-purple-400 drop-shadow-[0_0_8px_rgba(139,92,246,0.8)]" />
            </motion.div>

            <motion.h1
              className="text-4xl font-black tracking-tight"
              style={{
                background: "linear-gradient(90deg,#818cf8,#c084fc,#f472b6,#38bdf8,#818cf8)",
                backgroundSize: "300% auto",
                WebkitBackgroundClip: "text",
                WebkitTextFillColor: "transparent",
                animation: "shine 5s linear infinite",
              }}
            >
              System Health
            </motion.h1>
          </div>

          <motion.p
            className="text-xs text-purple-300/60 tracking-[0.3em] uppercase"
            initial={{ opacity: 0, letterSpacing: "0.1em" }}
            animate={{ opacity: 1, letterSpacing: "0.3em" }}
            transition={{ delay: 0.4, duration: 0.8 }}
          >
            Real-time infrastructure monitor
          </motion.p>

          <AnimatePresence mode="wait">
            {lastChecked && (
              <motion.p
                key={lastChecked.toISOString()}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="text-xs text-white/30"
              >
                Last checked · {lastChecked.toLocaleTimeString()} · Check #{checkCount}
              </motion.p>
            )}
          </AnimatePresence>
        </motion.div>

        {/* ── Overall pill badge ── */}
        <motion.div
          initial={{ opacity: 0, scale: 0.7 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.25, type: "spring", stiffness: 200 }}
          className="flex justify-center"
        >
          <AnimatePresence mode="wait">
            <motion.div
              key={checking ? "chk" : allOk ? "ok" : "bad"}
              initial={{ opacity: 0, scale: 0.8, y: 8 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.8, y: -8 }}
              transition={{ duration: 0.35 }}
              className="flex items-center gap-2 px-6 py-2.5 rounded-full border text-sm font-bold tracking-wide"
              style={
                checking
                  ? { background: "rgba(129,140,248,0.08)", borderColor: "#818cf888", color: "#a5b4fc" }
                  : allOk
                  ? { background: "rgba(16,185,129,0.1)", borderColor: "#10b981", color: "#6ee7b7", boxShadow: "0 0 20px rgba(16,185,129,0.3), 0 0 40px rgba(16,185,129,0.1)" }
                  : { background: "rgba(239,68,68,0.1)", borderColor: "#ef4444", color: "#fca5a5", boxShadow: "0 0 20px rgba(239,68,68,0.3)" }
              }
            >
              <motion.span
                animate={checking ? { rotate: 360 } : {}}
                transition={{ repeat: Infinity, duration: 1, ease: "linear" }}
              >
                {checking ? <Loader2 size={14} /> : allOk ? <CheckCircle2 size={14} /> : <AlertTriangle size={14} />}
              </motion.span>
              {checking
                ? <TypingText text="Scanning services…" />
                : allOk
                ? "All Systems Operational"
                : "Service Degraded"}
            </motion.div>
          </AnimatePresence>
        </motion.div>

        {/* ── Service cards ── */}
        <div className="space-y-4">
          {services.map((s, i) => {
            const isOk      = s.status === "ok";
            const isBad     = s.status === "degraded";
            const isChecking = s.status === "checking";
            const glow = isOk ? "#10b981" : isBad ? "#ef4444" : "#818cf8";
            const iconBg = isOk ? "rgba(16,185,129,0.15)" : isBad ? "rgba(239,68,68,0.15)" : "rgba(129,140,248,0.1)";

            return (
              <motion.div
                key={s.key}
                initial={{ opacity: 0, x: i % 2 === 0 ? -60 : 60, rotateY: 15 }}
                animate={{ opacity: 1, x: 0, rotateY: 0 }}
                transition={{ delay: i * 0.15, duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                whileHover={{ scale: 1.03, y: -5, transition: { duration: 0.2 } }}
                className="relative rounded-2xl overflow-hidden p-5 cursor-default"
                style={{
                  background: "rgba(255,255,255,0.035)",
                  border: `1px solid ${isChecking ? "rgba(129,140,248,0.2)" : glow + "55"}`,
                  boxShadow: isChecking
                    ? "none"
                    : `0 0 25px ${glow}1a, 0 4px 30px rgba(0,0,0,0.4), inset 0 0 20px rgba(0,0,0,0.2)`,
                  backdropFilter: "blur(24px)",
                }}
              >
                {/* Top accent bar */}
                <motion.div
                  className="absolute top-0 left-0 right-0 h-0.5"
                  style={{ background: `linear-gradient(90deg, transparent, ${glow}, transparent)` }}
                  animate={{ opacity: isChecking ? [0.2, 0.8, 0.2] : 1 }}
                  transition={{ repeat: Infinity, duration: 2 }}
                />

                {/* Scan line while checking */}
                <ScanLine active={isChecking} />

                {/* Corner glow */}
                <div
                  className="absolute top-0 right-0 w-20 h-20 rounded-full pointer-events-none"
                  style={{ background: `radial-gradient(circle, ${glow}15, transparent 70%)`, filter: "blur(10px)" }}
                />

                <div className="flex items-center gap-4">
                  {/* Icon */}
                  <div className="relative flex-shrink-0">
                    <motion.div
                      className="w-14 h-14 rounded-2xl flex items-center justify-center"
                      style={{ background: iconBg }}
                      animate={isChecking ? { scale: [1, 1.05, 1] } : {}}
                      transition={{ repeat: Infinity, duration: 1.2 }}
                    >
                      {isChecking
                        ? <Loader2 size={24} className="animate-spin" style={{ color: glow }} />
                        : s.key === "api"
                        ? <Wifi size={24} style={{ color: glow }} />
                        : s.key === "models"
                        ? <Cpu size={24} style={{ color: glow }} />
                        : <Database size={24} style={{ color: glow }} />
                      }
                    </motion.div>
                    <OrbitRing color={glow} active={isOk} />
                    {isOk && <OrbitDot color={glow} />}
                  </div>

                  {/* Info */}
                  <div className="flex-1 min-w-0">
                    <AnimatePresence mode="wait">
                      <motion.p
                        key={s.status}
                        initial={{ opacity: 0, y: 4 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -4 }}
                        className="text-base font-bold text-white/90"
                      >
                        {s.name}
                      </motion.p>
                    </AnimatePresence>
                    <p className="text-xs text-white/35 mt-0.5">{s.description}</p>
                    {s.detail && <p className="text-[11px] font-mono text-indigo-300/80 mt-1">{s.detail}</p>}
                    {!isChecking && <LatencyBar latency={s.latency} />}
                    {isChecking && (
                      <motion.div
                        className="w-full h-1.5 rounded-full bg-white/10 overflow-hidden mt-2"
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                      >
                        <motion.div
                          className="h-full bg-purple-500/50 rounded-full"
                          animate={{ x: ["-100%", "200%"] }}
                          transition={{ repeat: Infinity, duration: 1.4, ease: "easeInOut" }}
                          style={{ width: "40%" }}
                        />
                      </motion.div>
                    )}
                  </div>

                  {/* Status indicator */}
                  <div className="flex-shrink-0 flex flex-col items-center gap-1.5">
                    <AnimatePresence mode="wait">
                      {isChecking ? (
                        <motion.span
                          key="checking"
                          initial={{ scale: 0 }}
                          animate={{ scale: 1 }}
                          exit={{ scale: 0 }}
                          className="w-4 h-4 rounded-full bg-purple-500/40 animate-pulse"
                        />
                      ) : (
                        <motion.div
                          key="done"
                          initial={{ scale: 0, rotate: -90 }}
                          animate={{ scale: 1, rotate: 0 }}
                          exit={{ scale: 0 }}
                          transition={{ type: "spring", stiffness: 300, damping: 15 }}
                          className="flex flex-col items-center gap-1"
                        >
                          <motion.div
                            className="w-3.5 h-3.5 rounded-full"
                            style={{ background: glow, boxShadow: `0 0 8px ${glow}` }}
                            animate={{ opacity: [1, 0.3, 1], scale: [1, 1.2, 1] }}
                            transition={{ repeat: Infinity, duration: 1.8 }}
                          />
                          <motion.span
                            className="text-[10px] font-extrabold tracking-[0.15em] uppercase"
                            style={{ color: glow }}
                            animate={{ opacity: [0.7, 1, 0.7] }}
                            transition={{ repeat: Infinity, duration: 2.5 }}
                          >
                            {s.status}
                          </motion.span>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                </div>
              </motion.div>
            );
          })}
        </div>

        {/* ── Stat mini cards ── */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.6 }}
          className="flex gap-3"
        >
          <StatCard icon={<Cpu size={14} />} label="Services" value={`${services.length}`} color="#818cf8" delay={0.6} />
          <StatCard icon={<Globe size={14} />} label="Avg Latency" value={checking ? "—" : `${Math.round(avgLatency)} ms`} color="#0ea5e9" delay={0.7} />
          <StatCard icon={<Lock size={14} />} label="Checks Run" value={`${checkCount}`} color="#10b981" delay={0.8} />
          <StatCard icon={<Server size={14} />} label="Uptime" value="✓" color="#c084fc" delay={0.9} />
        </motion.div>

        {/* ── Bottom row ── */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.65 }}
          className="flex items-center justify-between px-1"
        >
          <div className="flex items-center gap-2 text-white/35 text-xs">
            <motion.div
              animate={{ rotate: [0, 360] }}
              transition={{ repeat: Infinity, duration: 4, ease: "linear" }}
            >
              <Activity size={13} className="text-purple-400" />
            </motion.div>
            <span>Session uptime</span>
            <UptimeCounter />
          </div>

          <motion.button
            onClick={check}
            disabled={checking}
            whileHover={{ scale: 1.08, boxShadow: "0 6px 25px rgba(99,102,241,0.6)" }}
            whileTap={{ scale: 0.93 }}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold tracking-wide text-white disabled:opacity-50 disabled:cursor-not-allowed relative overflow-hidden"
            style={{ background: "linear-gradient(135deg,#6366f1,#8b5cf6)", boxShadow: "0 4px 18px rgba(99,102,241,0.45)" }}
          >
            <motion.div
              className="absolute inset-0 bg-white/10"
              initial={{ x: "-100%" }}
              whileHover={{ x: "100%" }}
              transition={{ duration: 0.4 }}
            />
            {checking
              ? <Loader2 size={13} className="animate-spin relative z-10" />
              : <motion.span animate={{ rotate: checking ? 360 : 0 }} transition={{ duration: 0.5 }}>
                  <RefreshCw size={13} className="relative z-10" />
                </motion.span>
            }
            <span className="relative z-10">Refresh</span>
          </motion.button>
        </motion.div>

        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1 }}
          className="text-center text-xs text-white/15 flex items-center justify-center gap-1"
        >
          <motion.span animate={{ opacity: [0.5, 1, 0.5] }} transition={{ repeat: Infinity, duration: 2 }}>
            <Zap size={10} className="text-yellow-400" />
          </motion.span>
          Auto-checks on load · manual refresh available
        </motion.p>
      </div>

      <style>{`
        @keyframes shine {
          0%   { background-position: 0% center; }
          100% { background-position: 300% center; }
        }
      `}</style>
    </div>
  );
}
