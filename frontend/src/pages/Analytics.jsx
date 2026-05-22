// pages/Analytics.jsx -- Phase 2 ETL analytics dashboard
//
// Reads from pre-computed analytics tables populated by the ETL pipeline
// (etl/run_etl.py). Supervisors and admins can also trigger an ETL refresh
// from this page via POST /analytics/refresh.
import React, { useEffect, useState } from "react";
import { AnalyticsService } from "../services/analytics.js";
import { PriorityBadge } from "../components/Badge.jsx";

function HBar({ value, max, color = "var(--primary)" }) {
  const pct = max > 0 ? Math.round((value / max) * 100) : 0;
  return (
    <div style={{
      background: "#eef2f7", height: 12, borderRadius: 6, overflow: "hidden",
      minWidth: 80, flex: 1,
    }}>
      <div style={{ width: `${pct}%`, height: "100%", background: color, transition: "width .3s" }} />
    </div>
  );
}

function Section({ title, action, children }) {
  return (
    <div className="card">
      <div className="card-header">
        <h3 className="tight">{title}</h3>
        {action}
      </div>
      {children}
    </div>
  );
}

export default function Analytics() {
  const [summary, setSummary] = useState(null);
  const [sla, setSla] = useState([]);
  const [cats, setCats] = useState([]);
  const [trend, setTrend] = useState([]);
  const [agents, setAgents] = useState([]);
  const [runs, setRuns] = useState([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadAll() {
    setErr("");
    try {
      const [s, b, c, t, a, r] = await Promise.all([
        AnalyticsService.summary(),
        AnalyticsService.slaBreaches(),
        AnalyticsService.categoryTrends(),
        AnalyticsService.resolutionTrends(),
        AnalyticsService.agentPerformance(),
        AnalyticsService.runs(),
      ]);
      setSummary(s); setSla(b); setCats(c); setTrend(t); setAgents(a); setRuns(r);
    } catch (e) {
      setErr(e.detail || "Could not load analytics");
    }
  }

  useEffect(() => { loadAll(); }, []);

  async function runEtl() {
    setBusy(true); setMsg(""); setErr("");
    try {
      const res = await AnalyticsService.refresh();
      setMsg(`ETL run #${res.etl_run_id} complete -- ${res.rows_loaded} rows loaded.`);
      await loadAll();
    } catch (e) {
      setErr(e.detail || "ETL refresh failed");
    } finally {
      setBusy(false);
      setTimeout(() => setMsg(""), 4000);
    }
  }

  if (err && !summary) return <div className="alert error">{err}</div>;
  if (!summary) return <div className="empty">Loading analytics…</div>;

  const maxBreach = Math.max(...sla.map((d) => d.breaches), 1);
  const maxCat = Math.max(...cats.map((c) => c.total), 1);
  const maxAgentResolved = Math.max(...agents.map((a) => a.resolved), 1);

  return (
    <div>
      <div className="card-header">
        <h2 className="tight">Analytics (ETL pipeline)</h2>
        <div className="flex-row" style={{ gap: 10 }}>
          {summary.last_run && (
            <small className="muted">
              Last ETL run: #{summary.last_run.id} ({new Date(summary.last_run.finished_at + "Z").toLocaleString()})
            </small>
          )}
          <button className="btn" disabled={busy} onClick={runEtl}>
            {busy ? "Running ETL…" : "Run ETL refresh"}
          </button>
        </div>
      </div>

      {msg && <div className="alert success">{msg}</div>}
      {err && <div className="alert error">{err}</div>}

      <div className="stat-grid">
        <div className="stat"><div className="label">Records analyzed</div><div className="value">{summary.fact_rows}</div></div>
        <div className="stat danger"><div className="label">SLA breaches</div><div className="value">{summary.sla_breaches}</div></div>
        <div className="stat warn"><div className="label">Breach rate</div><div className="value">{summary.breach_rate_pct}%</div></div>
        <div className="stat info"><div className="label">Avg resolution</div><div className="value">{summary.avg_resolution_hours ?? "—"} h</div></div>
        <div className="stat good"><div className="label">Avg satisfaction</div><div className="value">{summary.avg_satisfaction ?? "—"}</div></div>
        <div className="stat"><div className="label">Categories</div><div className="value">{summary.categories}</div></div>
      </div>

      <div className="two-col">
        <Section title="SLA breaches by day (last 30)">
          {sla.length === 0 ? (
            <div className="empty">No data yet — run the ETL pipeline.</div>
          ) : (
            <table>
              <thead><tr><th>Date</th><th>Total</th><th>Breaches</th><th>Visual</th></tr></thead>
              <tbody>
                {sla.slice(-30).map((d) => (
                  <tr key={d.bucket_date}>
                    <td className="code">{d.bucket_date}</td>
                    <td>{d.total}</td>
                    <td>{d.breaches}</td>
                    <td><HBar value={d.breaches} max={maxBreach} color="var(--danger)" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>

        <Section title="Categories">
          {cats.length === 0 ? (
            <div className="empty">No data yet.</div>
          ) : (
            <table>
              <thead>
                <tr><th>Category</th><th>Total</th><th>Breach %</th><th>Avg res (h)</th><th>Visual</th></tr>
              </thead>
              <tbody>
                {cats.map((c) => (
                  <tr key={c.category}>
                    <td>{c.category}</td>
                    <td>{c.total}</td>
                    <td>{c.total ? Math.round(100 * c.breaches / c.total) : 0}%</td>
                    <td>{c.avg_resolution_hours ?? "—"}</td>
                    <td><HBar value={c.total} max={maxCat} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>
      </div>

      <Section title="Monthly resolution trend by priority">
        {trend.length === 0 ? (
          <div className="empty">No data yet.</div>
        ) : (
          <table>
            <thead>
              <tr><th>Month</th><th>Priority</th><th>Avg resolution (h)</th><th>Complaints</th></tr>
            </thead>
            <tbody>
              {trend.map((t, idx) => (
                <tr key={idx}>
                  <td className="code">{t.month}</td>
                  <td><PriorityBadge priority={t.priority} /></td>
                  <td>{t.avg_resolution_hours ?? "—"}</td>
                  <td>{t.complaints}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      <Section title="Agent performance (from ETL dataset)">
        {agents.length === 0 ? (
          <div className="empty">No data yet.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Agent</th><th>Assigned</th><th>Resolved</th><th>Breaches</th>
                <th>Avg res (h)</th><th>Avg rating</th><th>Visual</th>
              </tr>
            </thead>
            <tbody>
              {agents.map((a) => (
                <tr key={a.agent_id + a.agent_name}>
                  <td>{a.agent_name}</td>
                  <td>{a.assigned}</td>
                  <td>{a.resolved}</td>
                  <td>{a.breached}</td>
                  <td>{a.avg_resolution_hours ?? "—"}</td>
                  <td>{a.avg_rating ?? "—"}</td>
                  <td><HBar value={a.resolved} max={maxAgentResolved} color="var(--good)" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      <Section title="ETL run history">
        {runs.length === 0 ? (
          <div className="empty">No ETL runs yet.</div>
        ) : (
          <table>
            <thead><tr><th>#</th><th>Source</th><th>Started</th><th>Finished</th><th>Extracted</th><th>Loaded</th><th>Status</th></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td className="code" title={r.source}>{(r.source || "").split(/[\\/]/).pop()}</td>
                  <td>{new Date(r.started_at + "Z").toLocaleString()}</td>
                  <td>{r.finished_at ? new Date(r.finished_at + "Z").toLocaleString() : "—"}</td>
                  <td>{r.rows_extracted}</td>
                  <td>{r.rows_loaded}</td>
                  <td>
                    <span className={`badge status-${r.status === "success" ? "resolved" : "escalated"}`}>
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>
    </div>
  );
}
