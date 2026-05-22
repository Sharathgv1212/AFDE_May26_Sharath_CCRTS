// pages/ComplaintsList.jsx — listing + filters (uses /search/complaints)
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ComplaintsService, CategoriesService, PRIORITY_OPTIONS, STATUS_OPTIONS } from "../services/complaints.js";
import { StatusBadge, PriorityBadge } from "../components/Badge.jsx";
import { useAuth, hasRole } from "../services/auth.jsx";

const initialFilters = { q: "", status: "", priority: "", category_id: "" };

export default function ComplaintsList({ mode = "all" }) {
  const { user } = useAuth();
  const [rows, setRows] = useState([]);
  const [cats, setCats] = useState([]);
  const [filters, setFilters] = useState(initialFilters);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => { CategoriesService.list().then(setCats).catch(() => {}); }, []);
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [mode]);

  async function load(e) {
    if (e) e.preventDefault();
    setLoading(true); setErr("");
    try {
      const params = Object.fromEntries(
        Object.entries(filters).filter(([_, v]) => v !== "" && v !== null)
      );
      if (mode === "queue" && user) params.assigned_agent_id = user.id;
      if (mode === "escalations") params.status = "escalated";
      const data = await ComplaintsService.search(params);
      setRows(data);
    } catch (e) {
      setErr(e.detail || "Could not load complaints");
    } finally {
      setLoading(false);
    }
  }

  function set(k) { return (e) => setFilters({ ...filters, [k]: e.target.value }); }
  function clear() { setFilters(initialFilters); }

  const title = mode === "queue" ? "My queue" : mode === "escalations" ? "Escalations" : "All complaints";

  return (
    <div className="card">
      <div className="card-header">
        <h2 className="tight">{title}</h2>
        {hasRole(user, "customer") && (
          <Link to="/complaints/new" className="btn">+ New complaint</Link>
        )}
      </div>

      <form className="filters" onSubmit={load}>
        <input placeholder="Search subject, description, code…" value={filters.q} onChange={set("q")} />
        <select value={filters.status} onChange={set("status")}>
          <option value="">All statuses</option>
          {STATUS_OPTIONS.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
        </select>
        <select value={filters.priority} onChange={set("priority")}>
          <option value="">All priorities</option>
          {PRIORITY_OPTIONS.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <select value={filters.category_id} onChange={set("category_id")}>
          <option value="">All categories</option>
          {cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <button type="submit" className="btn">Apply</button>
        <button type="button" className="btn secondary" onClick={() => { clear(); setTimeout(load, 0); }}>Reset</button>
      </form>

      {err && <div className="alert error">{err}</div>}

      {loading ? (
        <div className="empty">Loading…</div>
      ) : rows.length === 0 ? (
        <div className="empty">No complaints match your filters.</div>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Code</th><th>Subject</th><th>Priority</th><th>Status</th><th>SLA due</th><th>Created</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}>
                <td><Link to={`/complaints/${c.id}`} className="code">{c.complaint_code}</Link></td>
                <td>{c.subject}</td>
                <td><PriorityBadge priority={c.priority} /></td>
                <td><StatusBadge status={c.status} /></td>
                <td>{new Date(c.sla_due_at + "Z").toLocaleString()}</td>
                <td>{new Date(c.created_at + "Z").toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
