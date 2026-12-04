/**
 * TenderGuard AI — App Shell
 *
 * ACTIVE ROUTES:
 *   /              Dashboard
 *   /tenders       Tender List
 *   /tenders/:id   Tender Detail
 *   /vendors/:id   Vendor Profile
 */
import {
  BrowserRouter, Routes, Route, Navigate,
  useLocation, Link,
} from "react-router-dom";
import { Suspense, lazy, useState, useEffect, useCallback, useRef } from "react";
import { AnimatePresence, motion, useMotionValue, useSpring, useTransform } from "framer-motion";
import { Toaster } from "react-hot-toast";
import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import ProtectedRoute from "@/components/ProtectedRoute";
import Sidebar from "@/components/Sidebar";
import CommandPalette from "@/components/CommandPalette";
import LoadingSpinner from "@/components/LoadingSpinner";
import { makePageVariants } from "@/lib/motion";

const Landing      = lazy(() => import("@/pages/Landing"));
const Login        = lazy(() => import("@/pages/Login"));
const Dashboard    = lazy(() => import("@/pages/Dashboard"));
const Tenders      = lazy(() => import("@/pages/Tenders"));
const TenderDetail = lazy(() => import("@/pages/TenderDetail"));
const Vendors      = lazy(() => import("@/pages/Vendors"));
const VendorProfile= lazy(() => import("@/pages/VendorProfile"));
const ReviewQueue  = lazy(() => import("@/pages/ReviewQueue"));

// Patent Novelty Claims
const CollusionNetwork      = lazy(() => import("@/pages/CollusionNetwork"));
const DepartmentContagion   = lazy(() => import("@/pages/DepartmentContagion"));
const BidRiggingSimulator   = lazy(() => import("@/pages/BidRiggingSimulator"));
const BlockchainLedger      = lazy(() => import("@/pages/BlockchainLedger"));
const ModelStudio           = lazy(() => import("@/pages/ModelStudio"));

// Governance Portals
const GovernmentPortal      = lazy(() => import("@/pages/GovernmentPortal"));
const VendorPortal          = lazy(() => import("@/pages/VendorPortal"));
const PublicPortal          = lazy(() => import("@/pages/PublicPortal"));

const Upload       = lazy(() => import("@/pages/Upload"));
const Health       = lazy(() => import("@/pages/Health"));
const About        = lazy(() => import("@/pages/About"));

const ROUTE_DEPTH: Record<string, number> = {
  "/dashboard":    0,
  "/tenders":      1,
  "/vendors":      1,
  "/review-queue": 1,
  "/collusion":    1,
  "/contagion":    1,
  "/simulator":    1,
  "/integrity":    1,
  "/model-studio": 1,
  "/portal":       1,
  "/upload":       1,
  "/health":       1,
  "/about":        1,
};

function getDepth(p: string): number {
  if (p.match(/^\/tenders\/\d+/)) return 2;
  if (p.match(/^\/vendors\/\d+/)) return 2;
  return ROUTE_DEPTH["/" + p.split("/")[1]] ?? 1;
}

/* ── Global cursor glow (follows mouse with spring) ─────────────────────────── */
function CursorGlow() {
  const x = useMotionValue(-400);
  const y = useMotionValue(-400);
  const springX = useSpring(x, { stiffness: 60, damping: 18 });
  const springY = useSpring(y, { stiffness: 60, damping: 18 });

  useEffect(() => {
    const move = (e: MouseEvent) => { x.set(e.clientX); y.set(e.clientY); };
    window.addEventListener("mousemove", move);
    return () => window.removeEventListener("mousemove", move);
  }, [x, y]);

  return (
    <motion.div
      className="fixed pointer-events-none z-0 rounded-full"
      style={{
        width: 500,
        height: 500,
        background: "radial-gradient(circle, rgba(99,102,241,0.06) 0%, transparent 65%)",
        x: useTransform(springX, v => v - 250),
        y: useTransform(springY, v => v - 250),
      }}
    />
  );
}

/* ── Top progress bar that shows during route transitions ───────────────────── */
function RouteProgressBar({ pathname }: { pathname: string }) {
  const [visible, setVisible] = useState(false);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    setVisible(true);
    setWidth(0);
    const t1 = setTimeout(() => setWidth(70), 30);
    const t2 = setTimeout(() => setWidth(95), 300);
    const t3 = setTimeout(() => {
      setWidth(100);
      setTimeout(() => setVisible(false), 200);
    }, 500);
    return () => { clearTimeout(t1); clearTimeout(t2); clearTimeout(t3); };
  }, [pathname]);

  if (!visible) return null;
  return (
    <motion.div
      className="fixed top-0 left-0 right-0 h-0.5 z-50 pointer-events-none"
      style={{
        background: "linear-gradient(90deg, #6366f1, #c084fc, #f472b6)",
        width: `${width}%`,
        transition: "width 0.4s ease",
      }}
    />
  );
}

function PageWrapper({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const prevDepth = useRef(getDepth(location.pathname));
  const [dir, setDir] = useState<1 | -1 | 0>(1);

  useEffect(() => {
    const curr = getDepth(location.pathname);
    setDir(curr > prevDepth.current ? 1 : curr < prevDepth.current ? -1 : 0);
    prevDepth.current = curr;
  }, [location.pathname]);

  return (
    <>
      <RouteProgressBar pathname={location.pathname} />
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={location.pathname}
          variants={makePageVariants(dir)}
          initial="hidden"
          animate="visible"
          exit="exit"
        >
          {children}
        </motion.div>
      </AnimatePresence>
    </>
  );
}

function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const [cmdOpen,   setCmdOpen]   = useState(false);
  const location = useLocation();

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "k") {
      e.preventDefault();
      setCmdOpen(o => !o);
    }
  }, []);

  useEffect(() => {
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  return (
    <div className="flex h-screen overflow-hidden bg-surface-50 dark:bg-navy-950 relative">
      <CursorGlow />
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed(c => !c)}
        onSearch={() => setCmdOpen(true)}
      />

      <div className="flex-1 flex flex-col overflow-hidden">
        <main className="flex-1 overflow-y-auto">
          <div className="max-w-7xl mx-auto px-6 py-7">
            <Suspense fallback={<LoadingSpinner message="Loading…" />}>
              <PageWrapper>
                <Routes location={location}>
                  <Route path="/dashboard"    element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
                  <Route path="/tenders"      element={<ProtectedRoute><Tenders /></ProtectedRoute>} />
                  <Route path="/tenders/:id"  element={<ProtectedRoute><TenderDetail /></ProtectedRoute>} />
                  <Route path="/vendors"      element={<ProtectedRoute><Vendors /></ProtectedRoute>} />
                  <Route path="/vendors/:id"  element={<ProtectedRoute><VendorProfile /></ProtectedRoute>} />
                  <Route path="/review-queue" element={<ProtectedRoute><ReviewQueue /></ProtectedRoute>} />

                  {/* Patent Novelty Claims */}
                  <Route path="/collusion"    element={<ProtectedRoute><CollusionNetwork /></ProtectedRoute>} />
                  <Route path="/contagion"    element={<ProtectedRoute><DepartmentContagion /></ProtectedRoute>} />
                  <Route path="/simulator"    element={<ProtectedRoute><BidRiggingSimulator /></ProtectedRoute>} />
                  <Route path="/integrity"    element={<ProtectedRoute><BlockchainLedger /></ProtectedRoute>} />
                  <Route path="/model-studio" element={<ProtectedRoute><ModelStudio /></ProtectedRoute>} />

                  {/* Multi-Role Governance Portals */}
                  <Route path="/portal/authority"     element={<ProtectedRoute requireAdmin><GovernmentPortal /></ProtectedRoute>} />
                  <Route path="/portal/vendor"        element={<ProtectedRoute><VendorPortal /></ProtectedRoute>} />
                  <Route path="/portal/whistleblower" element={<PublicPortal />} />
                  <Route path="/portal/public"        element={<PublicPortal />} />

                  <Route path="/upload"     element={<ProtectedRoute requireAdmin><Upload /></ProtectedRoute>} />
                  <Route path="/health"     element={<ProtectedRoute><Health /></ProtectedRoute>} />
                  <Route path="/about"      element={<ProtectedRoute><About /></ProtectedRoute>} />
                  <Route path="*"           element={<Navigate to="/dashboard" replace />} />
                </Routes>
              </PageWrapper>
            </Suspense>
          </div>
        </main>

        <motion.footer
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5, duration: 0.3 }}
          className="px-6 py-2.5 border-t border-surface-200 dark:border-navy-800
                     text-[11px] text-surface-400 dark:text-navy-600 flex-shrink-0 flex items-center justify-between"
        >
          <span>TenderGuard AI · Government Tender Intelligence System · Mid-Semester Prototype</span>
          <Link to="/health" className="hover:text-indigo-500 dark:hover:text-indigo-400 font-medium transition-colors">
            System &amp; Database Health →
          </Link>
        </motion.footer>
      </div>

      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <Toaster
            position="top-right"
            toastOptions={{
              duration: 4000,
              style: {
                background:   "#1e293b",
                color:        "#f1f5f9",
                border:       "1px solid #334155",
                borderRadius: "12px",
                fontSize:     "13px",
                fontFamily:   "Manrope, sans-serif",
                fontWeight:   "600",
                padding:      "12px 16px",
                boxShadow:    "0 10px 30px -5px rgba(0,0,0,.3)",
              },
              success: { iconTheme: { primary: "#10B981", secondary: "#fff" } },
              error:   { iconTheme: { primary: "#EF4444", secondary: "#fff" } },
            }}
          />
          <Routes>
            <Route path="/" element={
              <Suspense fallback={<LoadingSpinner message="Loading TenderGuard AI..." />}><Landing /></Suspense>
            } />
            <Route path="/welcome" element={
              <Suspense fallback={<LoadingSpinner message="Loading TenderGuard AI..." />}><Landing /></Suspense>
            } />
            <Route path="/login" element={
              <Suspense fallback={<LoadingSpinner />}><Login /></Suspense>
            } />
            <Route path="/*" element={<AppShell />} />
          </Routes>
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  );
}
