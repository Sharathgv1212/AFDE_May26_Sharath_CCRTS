// pages/Register.jsx
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../services/auth.jsx";

export default function Register() {
  const { register, loading } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", phone: "", password: "" });
  const [err, setErr] = useState("");
  const [fields, setFields] = useState({});

  function set(k) { return (e) => setForm({ ...form, [k]: e.target.value }); }

  async function onSubmit(e) {
    e.preventDefault();
    setErr(""); setFields({});
    try {
      await register({ ...form, role: "customer" });
      nav("/");
    } catch (ex) {
      setErr(ex.detail || "Registration failed");
      setFields(ex.fieldErrors || {});
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-card card">
        <h2>Create an account</h2>
        <p className="sub">Sign up as a customer to register complaints.</p>
        {err && <div className="alert error">{err}</div>}
        <form onSubmit={onSubmit}>
          <div className="field">
            <label>Name</label>
            <input required value={form.name} onChange={set("name")} />
            {fields.name && <div className="field-error">{fields.name}</div>}
          </div>
          <div className="field">
            <label>Email</label>
            <input type="email" required value={form.email} onChange={set("email")} />
            {fields.email && <div className="field-error">{fields.email}</div>}
          </div>
          <div className="field">
            <label>Phone (optional)</label>
            <input type="tel" value={form.phone} onChange={set("phone")} />
          </div>
          <div className="field">
            <label>Password (min 6 chars)</label>
            <input type="password" minLength={6} required value={form.password} onChange={set("password")} />
            {fields.password && <div className="field-error">{fields.password}</div>}
          </div>
          <button className="btn" disabled={loading} style={{ width: "100%" }}>
            {loading ? "Creating..." : "Create account"}
          </button>
        </form>
        <div className="switch">
          Already have an account? <Link to="/login">Sign in</Link>
        </div>
      </div>
    </div>
  );
}
