import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, tokenStore } from "./api";

export type User = { id: string; name: string; email: string; has_profile: boolean };
type AuthResp = { token: string; user: User };

type AuthCtx = {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
};

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(() => !!tokenStore.get());

  useEffect(() => {
    if (!tokenStore.get()) return;
    // Only a 401 means the session is bad. A 503 or a network error (e.g. the free server is still
    // waking up) must not log the user out; api() retries those, and the token is kept.
    api<User>("/api/auth/me").then(setUser)
      .catch((e) => { if (e instanceof ApiError && e.status === 401) tokenStore.set(null); })
      .finally(() => setLoading(false));
  }, []);

  const finish = (r: AuthResp) => { tokenStore.set(r.token); setUser(r.user); };
  const login = useCallback(async (email: string, password: string) => {
    finish(await api<AuthResp>("/api/auth/login", { method: "POST", json: { email, password } }));
  }, []);
  const register = useCallback(async (name: string, email: string, password: string) => {
    finish(await api<AuthResp>("/api/auth/register", { method: "POST", json: { name, email, password } }));
  }, []);
  const navigate = useNavigate();
  const logout = useCallback(() => { navigate("/"); tokenStore.set(null); setUser(null); }, [navigate]);
  const refresh = useCallback(async () => { setUser(await api<User>("/api/auth/me")); }, []);

  return <Ctx.Provider value={{ user, loading, login, register, logout, refresh }}>{children}</Ctx.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth outside AuthProvider");
  return c;
}
