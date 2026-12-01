import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, tokenStore, User } from "./api/client";

interface AuthState {
  user: User | null;
  loading: boolean;
  isStaff: boolean;
  login: (studentId: string, password: string) => Promise<void>;
  register: (studentId: string, fullName: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(!!tokenStore.get());

  useEffect(() => {
    if (tokenStore.get()) {
      api.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false));
    }
    const onLogout = () => setUser(null);
    window.addEventListener("foundit:logout", onLogout);
    return () => window.removeEventListener("foundit:logout", onLogout);
  }, []);

  const login = useCallback(async (studentId: string, password: string) => {
    const r = await api.login(studentId, password);
    tokenStore.set(r.access_token);
    setUser(r.user);
  }, []);

  const register = useCallback(async (studentId: string, fullName: string, password: string) => {
    const r = await api.register(studentId, fullName, password);
    tokenStore.set(r.access_token);
    setUser(r.user);
  }, []);

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  const isStaff = user?.role === "staff" || user?.role === "admin";
  return (
    <AuthContext.Provider value={{ user, loading, isStaff, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
