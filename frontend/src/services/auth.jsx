// services/auth.jsx — auth context + hooks
import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../api.js";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("ccrts_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [loading, setLoading] = useState(false);

  // Validate token on mount; clear if stale.
  useEffect(() => {
    const token = localStorage.getItem("ccrts_token");
    if (!token || !user) return;
    api.get("/auth/me").catch(() => {
      logout();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function login(email, password) {
    setLoading(true);
    try {
      const { data } = await api.post("/auth/login", { email, password });
      localStorage.setItem("ccrts_token", data.token);
      localStorage.setItem("ccrts_user", JSON.stringify(data.user));
      setUser(data.user);
      return data.user;
    } finally {
      setLoading(false);
    }
  }

  async function register(payload) {
    setLoading(true);
    try {
      const { data } = await api.post("/auth/register", payload);
      localStorage.setItem("ccrts_token", data.token);
      localStorage.setItem("ccrts_user", JSON.stringify(data.user));
      setUser(data.user);
      return data.user;
    } finally {
      setLoading(false);
    }
  }

  function logout() {
    api.post("/auth/logout").catch(() => {});
    localStorage.removeItem("ccrts_token");
    localStorage.removeItem("ccrts_user");
    setUser(null);
  }

  return (
    <AuthCtx.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthCtx.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthCtx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

export function hasRole(user, ...roles) {
  return user && roles.includes(user.role);
}
