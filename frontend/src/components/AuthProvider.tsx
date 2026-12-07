"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  AuthSessionResponse,
  AuthUser,
  UserWorkspaceStats,
  apiGet,
  apiPost,
} from "@/lib/api";

type AuthContextValue = {
  user: AuthUser | null;
  stats: UserWorkspaceStats | null;
  loading: boolean;
  refreshSession: () => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue>({
  user: null,
  stats: null,
  loading: true,
  refreshSession: async () => {},
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [stats, setStats] = useState<UserWorkspaceStats | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const data = await apiGet<AuthSessionResponse>("/api/v1/auth/me");
      setUser(data.user);
      setStats(data.stats);
    } catch {
      setUser(null);
      setStats(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    apiGet<AuthSessionResponse>("/api/v1/auth/me", controller.signal)
      .then((data) => {
        setUser(data.user);
        setStats(data.stats);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setUser(null);
          setStats(null);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiPost("/api/v1/auth/logout", {});
    } catch {
      // Clear local state regardless
    } finally {
      setUser(null);
      setStats(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, stats, loading, refreshSession, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
