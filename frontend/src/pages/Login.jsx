// pages/Login.jsx
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../services/auth.jsx";

export default function Login() {
  const { login, loading } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");

  async function onSubmit(e) {
    e.preventDefault();
    setErr("");
    try {
      await login(email, password);
      nav("/");
    } catch (e) {
      setErr(e.detail || "Login failed");
    }
  }

  function quick(role) {
    const presets = {
      admin: ["admin@ccrts.example.com", "password123"],
      supervisor: ["supervisor@ccrts.example.com", "password123"],
      agent: ["aman.agent@ccrts.example.com", "password123"],
      customer: ["rahul@example.com", "password123"],
    };
    const [e, p] = presets[role];
    setEmail(e); setPassword(p);
  }

  return (
    <div className="auth-shell">
      <div className="auth-card card">
        <h2>Sign in to CCRTS</h2>
        <p className="sub">Customer Complaint &amp; Resolution Tracking System</p>
        {err && <div className="alert error">{err}</div>}
        <form onSubmit={onSubmit}>
          <div className="field">
            <label>Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
          </div>
          <div className="field">
            <label>Password</label>
            <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <button className="btn" disabled={loading} style={{ width: "100%" }}>
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>
        <div className="spacer-12" />
        <div className="muted" style={{ fontSize: "0.82rem" }}>Demo accounts (password: <code>password123</code>):</div>
        <div className="btn-row" style={{ marginTop: 8 }}>
          <button className="btn small secondary" type="button" onClick={() => quick("admin")}>Admin</button>
          <button className="btn small secondary" type="button" onClick={() => quick("supervisor")}>Supervisor</button>
          <button className="btn small secondary" type="button" onClick={() => quick("agent")}>Agent</button>
          <button className="btn small secondary" type="button" onClick={() => quick("customer")}>Customer</button>
        </div>
        <div className="switch">
          New here? <Link to="/register">Create a customer account</Link>
        </div>
      </div>
    </div>
  );
}
