/**
 * Administration & Settings Page
 * Real user profile, password update, scoring configuration, DB health, and theme controls.
 */
import { useEffect, useState, type FormEvent } from "react";
import {
  Settings as SettingsIcon, User, Shield, Palette, Database,
  CheckCircle2, AlertTriangle, RefreshCw, KeyRound, Sliders,
  Cookie, LogOut, Trash2,
} from "lucide-react";
import toast from "react-hot-toast";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";
import {
  changePasswordApi, fetchDbHealth, fetchScoringConfig,
  fetchSessionsApi, revokeSessionApi, logoutAllApi, type SessionInfo,
} from "@/services/api";
import type { HealthResponse, ScoringConfig } from "@/types";

export default function Settings() {
  const { user, logout } = useAuth();
  const { isDark, toggle: toggleTheme } = useTheme();

  const [dbHealth, setDbHealth] = useState<HealthResponse | null>(null);
  const [scoringCfg, setScoringCfg] = useState<ScoringConfig | null>(null);
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [checking, setChecking] = useState(false);

  const [currentPw, setCurrentPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [savingPw, setSavingPw] = useState(false);

  const loadDiagnostics = async () => {
    setChecking(true);
    try {
      const [h, cfg, sess] = await Promise.all([
        fetchDbHealth().catch(() => ({ status: "degraded" as const, database: "unreachable" as const })),
        fetchScoringConfig().catch(() => null),
        fetchSessionsApi().catch(() => []),
      ]);
      setDbHealth(h);
      if (cfg) setScoringCfg(cfg);
      setSessions(sess);
    } finally {
      setChecking(false);
    }
  };

  const handleRevokeSession = async (sessionId: string, isCurrent: boolean) => {
    try {
      await revokeSessionApi(sessionId);
      if (isCurrent) {
        toast.success("Current session revoked.");
        logout();
        return;
      }
      setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
      toast.success("Session revoked.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to revoke session");
    }
  };

  const handleLogoutAll = async () => {
    try {
      await logoutAllApi();
      toast.success("Signed out of all devices.");
      logout();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to sign out of all devices");
    }
  };

  useEffect(() => {
    loadDiagnostics();
  }, []);

  const handlePasswordChange = async (e: FormEvent) => {
    e.preventDefault();
    if (newPw.length < 6) {
      toast.error("New password must be at least 6 characters.");
      return;
    }
    try {
      setSavingPw(true);
      await changePasswordApi(currentPw, newPw);
      toast.success("Password updated successfully.");
      setCurrentPw("");
      setNewPw("");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update password");
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="pb-4 border-b border-surface-200 dark:border-navy-800 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
            <SettingsIcon size={22} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-surface-900 dark:text-white">
              Administration &amp; Settings
            </h1>
            <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
              Account security, scoring parameters, database health, and display preferences
            </p>
          </div>
        </div>

        <button
          onClick={loadDiagnostics}
          disabled={checking}
          className="btn-secondary flex items-center gap-1.5 text-xs px-3 py-2"
        >
          <RefreshCw size={13} className={checking ? "animate-spin" : ""} />
          Refresh Status
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Account & Password */}
        <div className="card p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <User size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">Account Profile &amp; Password</h2>
          </div>

          <div className="p-3.5 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 text-xs space-y-1">
            <p><span className="text-surface-500">Name:</span> <span className="font-semibold text-surface-900 dark:text-white">{user?.name}</span></p>
            <p><span className="text-surface-500">Email:</span> <span className="font-mono text-surface-900 dark:text-white">{user?.email}</span></p>
          </div>

          <form onSubmit={handlePasswordChange} className="space-y-3 pt-1">
            <div>
              <label className="label text-xs">Current Password</label>
              <input
                type="password"
                required
                value={currentPw}
                onChange={(e) => setCurrentPw(e.target.value)}
                className="input text-sm"
                placeholder="Enter current password"
              />
            </div>
            <div>
              <label className="label text-xs">New Password (min 6 chars)</label>
              <input
                type="password"
                required
                minLength={6}
                value={newPw}
                onChange={(e) => setNewPw(e.target.value)}
                className="input text-sm"
                placeholder="Enter new password"
              />
            </div>
            <button type="submit" disabled={savingPw} className="btn-primary flex items-center gap-2 text-xs px-4 py-2">
              <KeyRound size={14} />
              {savingPw ? "Updating…" : "Update Password"}
            </button>
          </form>
        </div>

        {/* System & Database Health */}
        <div className="card p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <Database size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">System &amp; Database Health</h2>
          </div>

          <div className="flex items-center gap-3 p-4 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
            {dbHealth?.database === "connected" ? (
              <CheckCircle2 size={20} className="text-emerald-500 flex-shrink-0" />
            ) : (
              <AlertTriangle size={20} className="text-amber-500 flex-shrink-0" />
            )}
            <div>
              <p className="text-sm font-semibold text-surface-900 dark:text-white">
                PostgreSQL Database: {dbHealth?.database || "checking…"}
              </p>
              <p className="text-xs text-surface-500 dark:text-navy-400">
                API Status: {dbHealth?.status || "unknown"}
              </p>
            </div>
          </div>

          {/* Appearance */}
          <div className="pt-2 border-t border-surface-200 dark:border-navy-800 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Palette size={17} className="text-indigo-500" />
              <div>
                <p className="text-sm font-semibold text-surface-900 dark:text-white">Interface Theme</p>
                <p className="text-xs text-surface-500 dark:text-navy-400">
                  Currently using {isDark ? "Dark" : "Light"} theme
                </p>
              </div>
            </div>
            <button onClick={toggleTheme} className="btn-secondary text-xs px-3 py-1.5">
              Switch to {isDark ? "Light" : "Dark"}
            </button>
          </div>
        </div>

        {/* Active Sessions & Cookies */}
        <div className="card p-6 space-y-4 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Cookie size={18} className="text-indigo-500" />
              <div>
                <h2 className="text-base font-bold text-surface-900 dark:text-white">
                  Cookies &amp; Active Sessions
                </h2>
                <p className="text-xs text-surface-500 dark:text-navy-400">
                  Protected by <span className="font-mono">HttpOnly</span> + <span className="font-mono">SameSite=Lax</span> session cookie (<span className="font-mono">tg_session</span>) with server-side revocation
                </p>
              </div>
            </div>
            {sessions.length > 0 && (
              <button
                onClick={handleLogoutAll}
                className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 text-red-600 dark:text-red-400"
              >
                <LogOut size={13} /> Sign Out All Devices
              </button>
            )}
          </div>

          {sessions.length === 0 ? (
            <p className="text-xs text-surface-500">No active tracked sessions found.</p>
          ) : (
            <div className="divide-y divide-surface-200 dark:divide-navy-800 border border-surface-200 dark:border-navy-700 rounded-xl overflow-hidden">
              {sessions.map((s) => (
                <div key={s.session_id} className="p-3.5 flex flex-wrap items-center justify-between gap-3 bg-surface-50/50 dark:bg-navy-800/40 text-xs">
                  <div className="space-y-0.5 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-surface-900 dark:text-white">
                        {s.ip_address || "unknown IP"}
                      </span>
                      {s.is_current && (
                        <span className="px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 font-semibold text-[10px]">
                          Current Session
                        </span>
                      )}
                    </div>
                    <p className="text-surface-500 dark:text-navy-400 truncate max-w-xl">
                      {s.user_agent || "API / Browser Client"}
                    </p>
                    <p className="text-[11px] text-surface-400 dark:text-navy-500">
                      Started: {new Date(s.created_at).toLocaleString()} · Last active: {new Date(s.last_seen_at).toLocaleString()}
                    </p>
                  </div>
                  <button
                    onClick={() => handleRevokeSession(s.session_id, s.is_current)}
                    className="btn-secondary text-xs px-2.5 py-1.5 flex items-center gap-1 text-red-600 dark:text-red-400"
                  >
                    <Trash2 size={12} /> Revoke
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Active Scoring Configuration */}
        <div className="card p-6 space-y-4 lg:col-span-2">
          <div className="flex items-center gap-2.5">
            <Sliders size={18} className="text-indigo-500" />
            <h2 className="text-base font-bold text-surface-900 dark:text-white">Active Risk Scoring Configuration</h2>
          </div>

          {scoringCfg ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                <p className="text-surface-500">Model Version</p>
                <p className="font-mono font-bold text-indigo-500 mt-1 truncate">{String(scoringCfg.model_version ?? "v3.1")}</p>
              </div>
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                <p className="text-surface-500">Price Weight</p>
                <p className="font-bold text-surface-900 dark:text-white mt-1">{String(scoringCfg.weight_price_anomaly ?? "0.40")}</p>
              </div>
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                <p className="text-surface-500">Winner Weight</p>
                <p className="font-bold text-surface-900 dark:text-white mt-1">{String(scoringCfg.weight_repeated_winner ?? "0.30")}</p>
              </div>
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                <p className="text-surface-500">Relation Weight</p>
                <p className="font-bold text-surface-900 dark:text-white mt-1">{String(scoringCfg.weight_vendor_relation ?? "0.30")}</p>
              </div>
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                <p className="text-surface-500">Winner Window</p>
                <p className="font-bold text-surface-900 dark:text-white mt-1">{String(scoringCfg.repeated_winner_window ?? "50")} tenders</p>
              </div>
              <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700">
                <p className="text-surface-500">IF Contamination</p>
                <p className="font-bold text-surface-900 dark:text-white mt-1">{String(scoringCfg.isolation_forest_contamination ?? "0.10")}</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-surface-500 flex items-center gap-1.5">
              <Shield size={14} /> Unable to load scoring configuration from backend.
            </p>
          )}

          {/* Risk Thresholds & Permissions Scope */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-surface-200 dark:border-navy-800 text-xs">
            <div className="p-3.5 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700 space-y-1.5">
              <p className="font-bold text-surface-800 dark:text-white">Centralized Risk Classification Bands</p>
              <p className="text-surface-600 dark:text-navy-300">
                Low: <span className="font-mono">0–25</span> · Medium: <span className="font-mono">26–50</span> · High: <span className="font-mono">51–75</span> · Critical: <span className="font-mono">76–100</span>
              </p>
              <p className="text-[11px] text-surface-500 dark:text-navy-400">
                Single-bidder or missing detector inputs are explicitly classified as <span className="font-mono">insufficient_data</span>.
              </p>
            </div>
            <div className="p-3.5 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700 space-y-1.5">
              <p className="font-bold text-surface-800 dark:text-white">Role &amp; Access Permissions</p>
              <p className="text-surface-600 dark:text-navy-300">
                Signed-in Role: <span className="font-mono font-bold text-indigo-500 uppercase">{user?.role || "admin"}</span>
              </p>
              <p className="text-[11px] text-surface-500 dark:text-navy-400">
                Protected API routes require verified JWT + HttpOnly session cookie; administrative ingestion, rollback, and audit sealing require authorized privileges.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
