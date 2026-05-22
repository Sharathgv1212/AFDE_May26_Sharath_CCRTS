// pages/Users.jsx — admin user management
import React, { useEffect, useState } from "react";
import { UsersService } from "../services/complaints.js";
import { useAuth, hasRole } from "../services/auth.jsx";

const ROLES = ["customer", "agent", "supervisor", "admin"];

export default function Users() {
  const { user } = useAuth();
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");
  const [filterRole, setFilterRole] = useState("");
  const [search, setSearch] = useState("");
  const [form, setForm] = useState({ name: "", email: "", phone: "", password: "", role: "agent" });
  const [busy, setBusy] = useState(false);
  const [showAdd, setShowAdd] = useState(false);

  function load() {
    const params = {};
    if (filterRole) params.role = filterRole;
    if (search) params.search = search;
    UsersService.list(params).then(setRows).catch((e) => setErr(e.detail || "Failed"));
  }

  useEffect(load, [filterRole]);
  const canCreate = hasRole(user, "admin");

  async function addUser(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      await UsersService.create(form);
      setForm({ name: "", email: "", phone: "", password: "", role: "agent" });
      setShowAdd(false);
      load();
    } catch (ex) {
      setErr(ex.detail || "Could not create user");
    } finally { setBusy(false); }
  }

  async function changeRole(u, role) {
    try {
      await UsersService.update(u.id, { role });
      load();
    } catch (e) { setErr(e.detail || "Update failed"); }
  }

  return (
    <div className="card">
      <div className="card-header">
        <h2 className="tight">Users</h2>
        {canCreate && (
          <button className="btn" onClick={() => setShowAdd((v) => !v)}>
            {showAdd ? "Cancel" : "+ Add user"}
          </button>
        )}
      </div>

      {err && <div className="alert error">{err}</div>}

      {showAdd && canCreate && (
        <form className="card" style={{ marginBottom: 14 }} onSubmit={addUser}>
          <div className="filters">
            <input placeholder="Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <input type="email" placeholder="Email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            <input placeholder="Phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            <input type="password" placeholder="Password" minLength={6} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            <button className="btn" disabled={busy}>Add</button>
          </div>
        </form>
      )}

      <div className="filters">
        <input placeholder="Search name or email…" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select value={filterRole} onChange={(e) => setFilterRole(e.target.value)}>
          <option value="">All roles</option>
          {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
        <button className="btn" onClick={load}>Apply</button>
      </div>

      <table>
        <thead>
          <tr><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Created</th></tr>
        </thead>
        <tbody>
          {rows.map((u) => (
            <tr key={u.id}>
              <td>{u.name}</td>
              <td>{u.email}</td>
              <td>{u.phone || "—"}</td>
              <td>
                {canCreate ? (
                  <select value={u.role} onChange={(e) => changeRole(u, e.target.value)}>
                    {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                  </select>
                ) : u.role}
              </td>
              <td>{new Date(u.created_at + "Z").toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
