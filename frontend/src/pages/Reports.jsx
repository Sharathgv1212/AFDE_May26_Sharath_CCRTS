// pages/Reports.jsx — agent performance + category breakdown
import React, { useEffect, useState } from "react";
import { DashboardService } from "../services/complaints.js";

export default function Reports() {
  const [rows, setRows] = useState([]);
  const [stats, setStats] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    DashboardService.agents().then(setRows).catch((e) => setErr(e.detail || "Failed"));
    DashboardService.stats().then(setStats).catch(() => {});
  }, []);

  if (err) return <div className="alert error">{err}</div>;

  return (
    <div>
      <div className="card">
        <h2 className="card-title">Agent performance</h2>
        {rows.length === 0 ? (
          <div className="empty">No agents yet.</div>
        ) : (
          <table>
            <thead>
              <tr><th>Agent</th><th>Assigned</th><th>Resolved</th><th>Avg resolution (h)</th></tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.agent_id}>
                  <td>{r.agent_name}</td>
                  <td>{r.assigned}</td>
                  <td>{r.resolved}</td>
                  <td>{r.avg_resolution_hours ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {stats && (
        <div className="card">
          <h2 className="card-title">Complaints by category</h2>
          <table>
            <thead><tr><th>Category</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(stats.by_category).map(([k, v]) => (
                <tr key={k}><td>{k}</td><td>{v}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
