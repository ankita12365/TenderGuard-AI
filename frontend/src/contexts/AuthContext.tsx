/**
 * Auth context — Backend-verified JWT session management.
 */
import {
  createContext, useContext, useState, useCallback, useEffect,
  type ReactNode,
} from "react";
import type { AuthUser } from "@/types";
import { fetchMeApi, loginApi, logoutApi } from "@/services/api";

const STORAGE_KEY = "tg_auth_user";

interface AuthContextValue {
  user: AuthUser | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      return stored ? (JSON.parse(stored) as AuthUser) : null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    fetchMeApi()
      .then((me) => {
        const profile: AuthUser = { id: me.id, name: me.name, email: me.email, role: me.role };
        setUser(profile);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(profile));
      })
      .catch(() => {
        setUser(null);
        localStorage.removeItem(STORAGE_KEY);
      });
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await loginApi(email, password);
    const authUser: AuthUser = {
      id:    res.user.id,
      name:  res.user.name,
      email: res.user.email,
      role:  res.user.role,
    };
    setUser(authUser);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(authUser));
  }, []);

  const logout = useCallback(() => {
    logoutApi().catch(() => {});
    setUser(null);
    localStorage.removeItem(STORAGE_KEY);
  }, []);

  return (
    <AuthContext.Provider value={{ user, login, logout, isAdmin: user?.role === "admin" }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
