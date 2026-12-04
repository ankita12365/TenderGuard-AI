/**
 * Global search command palette — Cmd+K / Ctrl+K.
 * Searches tender titles in the already-loaded list and navigates on select.
 */
import { useEffect, useRef, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { Search, FileText, X, LayoutDashboard, Users } from "lucide-react";
import { fetchTenders } from "@/services/api";
import type { TenderListItem, RiskCategory } from "@/types";
import RiskBadge from "./RiskBadge";

function riskFromScore(s?: number): RiskCategory {
  if (s == null) return "low";
  const v = s * 100;
  if (v >= 76) return "critical";
  if (v >= 51) return "high";
  if (v >= 26) return "medium";
  return "low";
}

interface Props { open: boolean; onClose: () => void; }

export default function CommandPalette({ open, onClose }: Props) {
  const [query,   setQuery]   = useState("");
  const [items,   setItems]   = useState<(TenderListItem | { isNav: true; id: string; title: string; path: string; icon: React.ReactNode })[]>([]);
  const [all,     setAll]     = useState<TenderListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [cursor,  setCursor]  = useState(0);
  const inputRef  = useRef<HTMLInputElement>(null);
  const navigate  = useNavigate();

  // Load all tenders once when first opened
  useEffect(() => {
    if (open && all.length === 0) {
      setLoading(true);
      fetchTenders(0, 200)
        .then(r => { setAll(r); setItems(r.slice(0, 8)); })
        .catch(() => {})
        .finally(() => setLoading(false));
    }
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 50);
      setQuery("");
      setCursor(0);
    }
  }, [open]);

  useEffect(() => {
    const navs = [
      { isNav: true as const, id: "nav-dashboard", title: "Dashboard", path: "/dashboard", icon: <LayoutDashboard size={15} className="text-indigo-500" /> },
      { isNav: true as const, id: "nav-tenders", title: "Tenders", path: "/tenders", icon: <FileText size={15} className="text-indigo-500" /> },
      { isNav: true as const, id: "nav-vendors", title: "Vendors", path: "/vendors", icon: <Users size={15} className="text-indigo-500" /> },
    ];
    if (!query.trim()) { setItems([...navs, ...all.slice(0, 6)]); return; }
    const q = query.toLowerCase();
    const matchedNavs = navs.filter(n => n.title.toLowerCase().includes(q));
    const matchedTenders = all.filter(t =>
      t.title.toLowerCase().includes(q) ||
      (t.department ?? "").toLowerCase().includes(q)
    );
    setItems([...matchedNavs, ...matchedTenders].slice(0, 10));
    setCursor(0);
  }, [query, all]);

  const select = useCallback((t: any) => {
    if (t.isNav) navigate(t.path);
    else navigate(`/tenders/${t.id}`);
    onClose();
  }, [navigate, onClose]);

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown")  { e.preventDefault(); setCursor(c => Math.min(c + 1, items.length - 1)); }
    if (e.key === "ArrowUp")    { e.preventDefault(); setCursor(c => Math.max(c - 1, 0)); }
    if (e.key === "Enter")      { if (items[cursor]) select(items[cursor]); }
    if (e.key === "Escape")     { onClose(); }
  };

  return (
    <AnimatePresence>
      {open && (
        <>
          {/* Backdrop */}
          <motion.div
            key="backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            className="fixed inset-0 cmd-overlay z-50"
            onClick={onClose}
          />

          {/* Panel */}
          <motion.div
            key="panel"
            initial={{ opacity: 0, scale: 0.96, y: -12 }}
            animate={{ opacity: 1, scale: 1,    y: 0    }}
            exit={{ opacity: 0, scale: 0.96,    y: -8   }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="fixed top-[12%] left-1/2 -translate-x-1/2 w-full max-w-xl z-50
                       bg-white dark:bg-navy-800 rounded-2xl shadow-card-lg
                       border border-surface-200 dark:border-navy-700 overflow-hidden"
          >
            {/* Input */}
            <div className="flex items-center gap-3 px-4 py-3.5 border-b
                            border-surface-100 dark:border-navy-700">
              <Search size={18} className="text-surface-400 dark:text-navy-400 flex-shrink-0" />
              <input
                ref={inputRef}
                value={query}
                onChange={e => setQuery(e.target.value)}
                onKeyDown={handleKey}
                placeholder="Search tenders by title or department…"
                className="flex-1 bg-transparent text-sm text-surface-800
                           dark:text-navy-100 placeholder-surface-400
                           dark:placeholder-navy-500 outline-none"
              />
              <button onClick={onClose}
                className="text-surface-400 hover:text-surface-600 dark:text-navy-500">
                <X size={16} />
              </button>
            </div>

            {/* Results */}
            <div className="max-h-[360px] overflow-y-auto">
              {loading && (
                <p className="text-xs text-surface-400 text-center py-8">Loading tenders…</p>
              )}
              {!loading && items.length === 0 && (
                <p className="text-xs text-surface-400 text-center py-8">
                  {query ? "No tenders match your search." : "Start typing to search."}
                </p>
              )}
              {items.map((t, i) => {
                const isNav = "isNav" in t;
                return (
                <button
                  key={t.id}
                  onClick={() => select(t)}
                  onMouseEnter={() => setCursor(i)}
                  className={`w-full flex items-center gap-3 px-4 py-3 text-left
                              transition-colors border-b border-surface-50
                              dark:border-navy-700/60 last:border-0
                              ${i === cursor
                                ? "bg-indigo-50 dark:bg-indigo-900/30"
                                : "hover:bg-surface-50 dark:hover:bg-navy-700/50"}`}
                >
                  {isNav ? t.icon : <FileText size={15} className="text-surface-400 dark:text-navy-500 flex-shrink-0" />}
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-semibold text-surface-800 dark:text-navy-100 truncate">
                      {t.title}
                    </p>
                    {!isNav && t.department && (
                      <p className="text-xs text-surface-500 dark:text-navy-400 truncate mt-0.5">
                        {t.department}
                      </p>
                    )}
                  </div>
                  {!isNav && (
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <RiskBadge level={riskFromScore(t.risk_score)} size="sm" animate={false} />
                      <span className="text-[11px] text-surface-400 font-data">#{t.id}</span>
                    </div>
                  )}
                </button>
              )})}
            </div>

            {/* Footer hint */}
            <div className="px-4 py-2 border-t border-surface-100 dark:border-navy-700
                            flex items-center gap-4 text-[11px] text-surface-400 dark:text-navy-500">
              <span><kbd className="font-mono">↑↓</kbd> navigate</span>
              <span><kbd className="font-mono">↵</kbd> open</span>
              <span><kbd className="font-mono">Esc</kbd> close</span>
              {!loading && all.length > 0 && (
                <span className="ml-auto">{all.length} tenders</span>
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
