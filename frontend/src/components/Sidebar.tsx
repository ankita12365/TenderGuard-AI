/**
 * TenderGuard AI — Enterprise Auditing & Cartel Intelligence Sidebar
 */
import { useState } from "react";
import { NavLink, useNavigate, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutDashboard, FileText, Users, Upload,
  ChevronRight, Moon, Sun, LogOut, Search, Info,
  Network, Sliders, Database, Cpu, CheckSquare, Activity, ShieldAlert,
} from "lucide-react";
import clsx from "clsx";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  adminOnly?: boolean;
  badge?: string;
  badgeColor?: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const NAV_SECTIONS: NavSection[] = [
  {
    title: "Overview",
    items: [
      { to: "/dashboard",    label: "Dashboard",           icon: <LayoutDashboard size={16} /> },
      { to: "/tenders",      label: "Tender Intelligence", icon: <FileText        size={16} /> },
      { to: "/vendors",      label: "Vendor Intelligence", icon: <Users           size={16} /> },
    ],
  },
  {
    title: "Investigation",
    items: [
      { to: "/collusion",    label: "Collusion Network",   icon: <Network         size={16} /> },
      { to: "/review-queue", label: "Investigation Queue", icon: <CheckSquare     size={16} /> },
      { to: "/reports",      label: "Forensic Reports",    icon: <FileText        size={16} /> },
    ],
  },
  {
    title: "Data & AI",
    items: [
      { to: "/upload",       label: "Data Import Centre",  icon: <Upload          size={16} />, adminOnly: true },
      { to: "/model-studio", label: "Model Studio",        icon: <Cpu             size={16} /> },
      { to: "/simulator",    label: "Simulation Laboratory", icon: <Sliders       size={16} /> },
    ],
  },
  {
    title: "Administration",
    items: [
      { to: "/integrity",    label: "Audit & Integrity",   icon: <Database        size={16} /> },
      { to: "/settings",     label: "Settings",            icon: <Activity        size={16} />, adminOnly: true },
      { to: "/about",        label: "About & Docs",        icon: <Info            size={16} /> },
    ],
  },
];

interface Props { collapsed: boolean; onToggle: () => void; onSearch: () => void; }

export default function Sidebar({ collapsed, onToggle, onSearch }: Props) {
  const { user, logout, isAdmin } = useAuth();
  const { isDark, toggle: toggleTheme } = useTheme();
  const navigate   = useNavigate();
  const location   = useLocation();
  const [hoveredKey, setHoveredKey] = useState<string | null>(null);

  const handleLogout = () => { logout(); navigate("/login", { replace: true }); };

  return (
    <motion.aside
      animate={{ width: collapsed ? 68 : 240 }}
      transition={{ type: "spring", stiffness: 340, damping: 32 }}
      className="flex flex-col h-screen bg-navy-900 border-r border-navy-800 shadow-sidebar overflow-hidden flex-shrink-0 z-20 relative select-none"
    >
      {/* Brand Header */}
      <NavLink
        to="/"
        title="Return to Landing Page"
        className={clsx(
          "flex items-center h-16 px-3.5 border-b border-navy-800 flex-shrink-0 group hover:bg-navy-850/60 transition-colors",
          collapsed ? "justify-center" : "gap-2.5",
        )}
      >
        <motion.div
          className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 shadow-md bg-gradient-to-tr from-indigo-600 to-indigo-500"
          whileHover={{ rotate: [0, -10, 10, 0], scale: 1.1 }}
          transition={{ duration: 0.4 }}
        >
          <ShieldAlert size={17} className="text-white" />
        </motion.div>

        <AnimatePresence>
          {!collapsed && (
            <motion.div
              initial={{ opacity: 0, width: 0 }}
              animate={{ opacity: 1, width: "auto" }}
              exit={{ opacity: 0, width: 0 }}
              transition={{ duration: 0.17 }}
              className="overflow-hidden flex-1"
            >
              <p className="text-sm font-extrabold text-white tracking-tight leading-none whitespace-nowrap group-hover:text-indigo-400 transition-colors">
                TenderGuard <span className="text-[10px] font-black uppercase text-indigo-400 bg-indigo-500/20 px-1 py-0.5 rounded border border-indigo-500/30">AI</span>
              </p>
              <p className="text-[9px] font-medium text-indigo-300/60 mt-1 tracking-wide">
                Procurement Intelligence
              </p>
            </motion.div>
          )}
        </AnimatePresence>
      </NavLink>

      {/* Global Search shortcut */}
      <div className="px-2.5 pt-2.5 pb-1 flex-shrink-0">
        <motion.button
          onClick={onSearch}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.97 }}
          className={clsx(
            "w-full flex items-center gap-2 rounded-xl px-2.5 py-2",
            "bg-navy-800/80 hover:bg-navy-750 text-navy-400 hover:text-navy-100",
            "border border-navy-700/60 transition-colors text-xs font-medium",
            collapsed ? "justify-center" : "",
          )}
          title={collapsed ? "Search (⌘K)" : undefined}
        >
          <Search size={14} className="flex-shrink-0 text-navy-400" />
          <AnimatePresence>
            {!collapsed && (
              <motion.span
                initial={{ opacity: 0, width: 0 }}
                animate={{ opacity: 1, width: "auto" }}
                exit={{ opacity: 0, width: 0 }}
                className="overflow-hidden whitespace-nowrap flex-1 text-left text-xs"
              >
                Quick Search…
              </motion.span>
            )}
          </AnimatePresence>
          {!collapsed && (
            <kbd className="hidden sm:inline-flex px-1.5 py-0.5 rounded text-[9px] font-mono bg-navy-700/80 text-navy-300 border border-navy-600">⌘K</kbd>
          )}
        </motion.button>
      </div>

      {/* Categorized Navigation */}
      <nav className="flex-1 overflow-y-auto px-2 py-2 space-y-4 scrollbar-thin scrollbar-thumb-navy-700">
        {NAV_SECTIONS.map((sec, secIdx) => {
          const visibleItems = sec.items.filter(i => !i.adminOnly || isAdmin);
          if (visibleItems.length === 0) return null;

          return (
            <div key={sec.title} className="space-y-1">
              {!collapsed && (
                <p className="px-2 text-[10px] font-bold tracking-wider uppercase text-navy-500 mb-1">
                  {sec.title}
                </p>
              )}
              {collapsed && secIdx > 0 && (
                <div className="my-2 border-t border-navy-800/80 mx-2" />
              )}

              <div className="space-y-0.5">
                {visibleItems.map(item => {
                  const isActive = location.pathname === item.to || (item.to !== "/dashboard" && location.pathname.startsWith(item.to + "/"));
                  const isHovered = hoveredKey === item.to;

                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      title={collapsed ? item.label : undefined}
                      onMouseEnter={() => setHoveredKey(item.to)}
                      onMouseLeave={() => setHoveredKey(null)}
                      className={clsx(
                        "relative flex items-center gap-2.5 px-2.5 py-1.5 rounded-xl text-xs font-semibold transition-all group",
                        collapsed ? "justify-center px-0 py-2" : "",
                        isActive
                          ? "bg-indigo-600/20 text-indigo-200 border border-indigo-500/30 shadow-sm"
                          : "text-navy-300 hover:text-white hover:bg-navy-800/70 border border-transparent",
                      )}
                    >
                      <motion.span
                        className="flex-shrink-0"
                        animate={isHovered ? { rotate: [0, -8, 8, 0], scale: 1.15 } : { rotate: 0, scale: 1 }}
                        transition={{ duration: 0.3 }}
                      >
                        {item.icon}
                      </motion.span>

                      <AnimatePresence>
                        {!collapsed && (
                          <motion.div
                            initial={{ opacity: 0, width: 0 }}
                            animate={{ opacity: 1, width: "auto" }}
                            exit={{ opacity: 0, width: 0 }}
                            transition={{ duration: 0.15 }}
                            className="overflow-hidden whitespace-nowrap flex-1 flex items-center justify-between"
                          >
                            <span className="truncate">{item.label}</span>
                            {item.badge && (
                              <span
                                className={clsx(
                                  "text-[9px] font-extrabold px-1.5 py-0.2 rounded border ml-1",
                                  item.badgeColor || "bg-navy-700 text-navy-300 border-navy-600",
                                )}
                              >
                                {item.badge}
                              </span>
                            )}
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      {/* User Footer & Theme Toggle */}
      <div className="flex-shrink-0 border-t border-navy-800 px-2 py-2.5 space-y-1">
        <motion.button
          onClick={toggleTheme}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.96 }}
          className={clsx(
            "w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded-xl text-navy-400 hover:text-navy-200 hover:bg-navy-800 transition-colors text-xs font-medium",
            collapsed ? "justify-center" : "",
          )}
          title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
        >
          <motion.span
            animate={{ rotate: isDark ? 0 : 180 }}
            transition={{ duration: 0.4, ease: "easeInOut" }}
          >
            {isDark ? <Sun size={15} /> : <Moon size={15} />}
          </motion.span>
          <AnimatePresence>
            {!collapsed && (
              <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="whitespace-nowrap text-xs">
                {isDark ? "Light Theme" : "Dark Theme"}
              </motion.span>
            )}
          </AnimatePresence>
        </motion.button>

        {user && (
          <div className={clsx("flex items-center gap-2 px-2 py-1.5 rounded-xl bg-navy-800/40 border border-navy-700/40", collapsed ? "justify-center" : "")}>
            <motion.div
              className="w-6 h-6 rounded-full flex items-center justify-center text-white text-[11px] font-bold flex-shrink-0 shadow-sm bg-indigo-500"
              whileHover={{ scale: 1.15 }}
            >
              {user.name[0].toUpperCase()}
            </motion.div>
            <AnimatePresence>
              {!collapsed && (
                <motion.div initial={{ opacity: 0, width: 0 }} animate={{ opacity: 1, width: "auto" }} exit={{ opacity: 0, width: 0 }} className="flex-1 overflow-hidden">
                  <p className="text-xs font-semibold text-navy-200 truncate leading-none">{user.name}</p>
                  <p className="text-[9px] text-indigo-400 mt-0.5">TenderGuard User</p>
                </motion.div>
              )}
            </AnimatePresence>
            {!collapsed && (
              <motion.button
                onClick={handleLogout}
                whileHover={{ scale: 1.2, color: "#f87171" }}
                whileTap={{ scale: 0.9 }}
                className="text-navy-500 hover:text-rose-400 transition-colors p-1"
                title="Sign out"
              >
                <LogOut size={13} />
              </motion.button>
            )}
          </div>
        )}
      </div>

      {/* Collapse toggle button */}
      <motion.button
        onClick={onToggle}
        whileHover={{ scale: 1.15, backgroundColor: "#6366f1", color: "white", borderColor: "#6366f1" }}
        whileTap={{ scale: 0.9 }}
        className="absolute bottom-20 -right-3 w-6 h-6 rounded-full bg-navy-700 border border-navy-600 text-navy-300 flex items-center justify-center shadow-md transition-colors z-30"
        title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        <motion.span
          animate={{ rotate: collapsed ? 0 : 180 }}
          transition={{ duration: 0.3 }}
        >
          <ChevronRight size={12} />
        </motion.span>
      </motion.button>
    </motion.aside>
  );
}
