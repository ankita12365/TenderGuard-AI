/**
 * Auth context — frontend-only JWT simulation.
 *
 * The backend has no auth endpoint yet; this creates a signed mock token
 * with role claims so the UI can gate Admin-only routes without a real
 * auth server.  Two demo accounts are hard-coded:
 *   admin@tenderguard.gov   / admin123   → role: admin
 *   auditor@tenderguard.gov / audit123   → role: auditor
 *
 * Replace with a real /api/v1/auth/login call when the backend is ready.
 */
import {
  createContext, useContext, useState, useCallback,
  type ReactNode,
} from "react";
import type { AuthUser, UserRole } from "@/types";

// ---------------------------------------------------------------------------
// Demo credentials
// ---------------------------------------------------------------------------

const DEMO_USERS: Array<{ email: string; password: string; name: string; role: UserRole }> = [
  { email: "admin@tenderguard.gov",   password: "admin123", name: "System Administrator", role: "admin"   },
  { email: "auditor@tenderguard.gov", password: "audit123", name: "Senior Auditor",        role: "auditor" },
];

import { loginApi } from "@/services/api";

const STORAGE_KEY = "tg_auth_user";

// ---------------------------------------------------------------------------
// Context type
// ---------------------------------------------------------------------------

interface AuthContextValue {
  user: AuthUser | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

// ---------------------------------------------------------------------------
// Provider
// ---------------------------------------------------------------------------

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      return stored ? (JSON.parse(stored) as AuthUser) : null;
    } catch {
      return null;
    }
  });

  const login = useCallback(async (email: string, password: string) => {
    try {
      // Authenticate against backend /api/v1/auth/login endpoint
      const res = await loginApi(email, password);
      const authUser: AuthUser = {
        id:    res.user.id,
        name:  res.user.name,
        email: res.user.email,
        role:  res.user.role,
        token: res.access_token,
      };
      setUser(authUser);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(authUser));
    } catch (err: unknown) {
      // Fallback for offline/demo if backend is unreachable
      const found = DEMO_USERS.find(
        (u) => u.email.toLowerCase() === email.trim().toLowerCase() && u.password === password
      );
      if (found) {
        const authUser: AuthUser = {
          id:    found.role === "admin" ? "u-001" : "u-002",
          name:  found.name,
          email: found.email,
          role:  found.role,
          token: btoa(JSON.stringify({ sub: found.email, role: found.role, exp: Date.now() + 3_600_000 })),
        };
        setUser(authUser);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(authUser));
        return;
      }
      throw err instanceof Error ? err : new Error("Invalid email or password.");
    }
  }, []);

  const logout = useCallback(() => {
    setUser(null);
    localStorage.removeItem(STORAGE_KEY);
  }, []);

  return (
    <AuthContext.Provider value={{ user, login, logout, isAdmin: user?.role === "admin" }}>
      {children}
    </AuthContext.Provider>
  );
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
