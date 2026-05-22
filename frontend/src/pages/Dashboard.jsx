// pages/Dashboard.jsx — counts, SLA breaches, avg resolution time, recent complaints
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { DashboardService, ComplaintsService } from "../services/complaints.js";
import { StatusBadge, PriorityBadge } from "../components/Badge.jsx";
import { useAuth, hasRole } from "../services/auth.jsx";

export default function Dashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [err, setErr] = useState("");
  const [slaInfo, setSlaInfo] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { load(); }, []);

  async function load() {
    try {
      const s = await DashboardService.stats();
      setStats(s);
    } catch (e) {
      setErr(e.detail || "Could not load dashboard");
    }
  }

  async function runSla() {
    if (!hasRole(user, "supervisor", "admin")) return;
    setBusy(true);
    try {
      const res = await ComplaintsService.checkSla();
      setSlaInfo(res);
      await load();
    } finally {
      setBusy(false);
    }
  }

  if (err) return <div className="alert error">{err}</div>;
  if (!stats) return <div className="empty">Loading dashboard…</div>;

  return (
    <div>
      <div className="card-header">
        <h2 className="tight">Dashboard</h2>
        {hasRole(user, "supervisor", "admin") && (
          <button className="btn warn" disabled={busy} onClick={runSla}>
            {busy ? "Checking SLA…" : "Run SLA check"}
          </button>
        )}
      </div>

      {slaInfo && (
        <div className="alert info">
          Checked {slaInfo.checked} active complaints. Newly escalated: {slaInfo.newly_escalated}
          {slaInfo.escalated_codes.length > 0 && <> — <code className="code">{slaInfo.escalated_codes.join(", ")}</code></>}.
        </div>
      )}

      <div className="stat-grid">
        <div className="stat"><div className="label">Total</div><div className="value">{stats.total_complaints}</div></div>
        <div className="stat info"><div className="label">Open</div><div className="value">{stats.open_complaints}</div></div>
        <div className="stat warn"><div className="label">In progress</div><div className="value">{stats.in_progress_complaints}</div></div>
        <div className="stat good"><div className="label">Resolved</div><div className="value">{stats.resolved_complaints}</div></div>
        <div className="stat"><div className="label">Closed</div><div className="value">{stats.closed_complaints}</div></div>
        <div className="stat danger"><div className="label">Escalated</div><div className="value">{stats.escalated_complaints}</div></div>
        <div className="stat danger"><div className="label">SLA breaches</div><div className="value">{stats.sla_breaches}</div></div>
        <div className="stat"><div className="label">Avg resolution (h)</div><div className="value">{stats.avg_resolution_hours ?? "—"}</div></div>
      </div>

      <div className="two-col">
        <div className="card">
          <h3 className="card-title">Recent complaints</h3>
          {stats.recent_complaints.length === 0 && <div className="empty">No complaints yet.</div>}
          {stats.recent_complaints.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Code</th><th>Subject</th><th>Priority</th><th>Status</th><th>Created</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_complaints.map((c) => (
                  <tr key={c.id}>
                    <td><Link to={`/complaints/${c.id}`} className="code">{c.complaint_code}</Link></td>
                    <td>{c.subject}</td>
                    <td><PriorityBadge priority={c.priority} /></td>
                    <td><StatusBadge status={c.status} /></td>
                    <td>{new Date(c.created_at + "Z").toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        <div>
          <div className="card">
            <h3 className="card-title">By priority</h3>
            {Object.entries(stats.by_priority).map(([k, v]) => (
              <div key={k} className="flex-row" style={{ justifyContent: "space-between", padding: "4px 0" }}>
                <PriorityBadge priority={k} /><strong>{v}</strong>
              </div>
            ))}
          </div>
          <div className="card">
            <h3 className="card-title">By status</h3>
            {Object.entries(stats.by_status).map(([k, v]) => (
              <div key={k} className="flex-row" style={{ justifyContent: "space-between", padding: "4px 0" }}>
                <StatusBadge status={k} /><strong>{v}</strong>
              </div>
            ))}
          </div>
          <div className="card">
            <h3 className="card-title">By category</h3>
            {Object.keys(stats.by_category).length === 0 && <div className="muted">No data.</div>}
            {Object.entries(stats.by_category).map(([k, v]) => (
              <div key={k} className="flex-row" style={{ justifyContent: "space-between", padding: "4px 0" }}>
                <span>{k}</span><strong>{v}</strong>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
