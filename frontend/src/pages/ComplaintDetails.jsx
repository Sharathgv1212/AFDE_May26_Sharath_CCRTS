// pages/ComplaintDetails.jsx — full detail + workflow controls + feedback
import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ComplaintsService, UsersService, STATUS_OPTIONS } from "../services/complaints.js";
import { StatusBadge, PriorityBadge } from "../components/Badge.jsx";
import StarRating from "../components/StarRating.jsx";
import { useAuth, hasRole } from "../services/auth.jsx";
import { api } from "../api.js";

export default function ComplaintDetails() {
  const { id } = useParams();
  const { user } = useAuth();
  const [c, setC] = useState(null);
  const [agents, setAgents] = useState([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  // form state
  const [agentId, setAgentId] = useState("");
  const [nextStatus, setNextStatus] = useState("");
  const [statusNote, setStatusNote] = useState("");
  const [resolution, setResolution] = useState("");
  const [rating, setRating] = useState(0);
  const [feedbackComments, setFeedbackComments] = useState("");
  const [file, setFile] = useState(null);

  useEffect(() => { load(); /* eslint-disable-next-line */ }, [id]);
  useEffect(() => {
    if (!hasRole(user, "supervisor", "admin")) return;
    UsersService.list({ role: "agent" }).then(setAgents).catch(() => {});
  }, [user]);

  async function load() {
    setErr(""); setMsg("");
    try {
      const data = await ComplaintsService.get(id);
      setC(data);
      setResolution(data.resolution_notes || "");
    } catch (e) {
      setErr(e.detail || "Could not load complaint");
    }
  }

  function flash(text) {
    setMsg(text);
    setTimeout(() => setMsg(""), 3000);
  }

  async function doAssign() {
    if (!agentId) return;
    try { await ComplaintsService.assign(id, parseInt(agentId, 10)); flash("Assigned."); load(); }
    catch (e) { setErr(e.detail || "Assignment failed"); }
  }
  async function doStatus() {
    if (!nextStatus) return;
    try { await ComplaintsService.changeStatus(id, nextStatus, statusNote || null); flash(`Status -> ${nextStatus}`); setStatusNote(""); setNextStatus(""); load(); }
    catch (e) { setErr(e.detail || "Status change failed"); }
  }
  async function doResolve() {
    if (!resolution.trim()) return;
    try { await ComplaintsService.resolve(id, resolution); flash("Resolved."); load(); }
    catch (e) { setErr(e.detail || "Resolve failed"); }
  }
  async function doReopen() {
    try { await ComplaintsService.reopen(id); flash("Reopened."); load(); }
    catch (e) { setErr(e.detail || "Reopen failed"); }
  }
  async function doFeedback() {
    if (!rating) return;
    try { await ComplaintsService.feedback(id, rating, feedbackComments); flash("Feedback recorded."); load(); }
    catch (e) { setErr(e.detail || "Feedback failed"); }
  }
  async function doUpload() {
    if (!file) return;
    try { await ComplaintsService.uploadAttachment(id, file); flash("Attachment uploaded."); setFile(null); load(); }
    catch (e) { setErr(e.detail || "Upload failed"); }
  }
  async function downloadAttachment(att) {
    const token = localStorage.getItem("ccrts_token");
    const resp = await api.get(`/complaints/${id}/attachments/${att.id}/download`, {
      responseType: "blob",
      headers: { Authorization: `Bearer ${token}` },
    });
    const url = URL.createObjectURL(resp.data);
    const a = document.createElement("a");
    a.href = url; a.download = att.file_name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  if (err && !c) return <div className="alert error">{err}</div>;
  if (!c) return <div className="empty">Loading…</div>;

  const canEdit = hasRole(user, "agent", "supervisor", "admin");
  const canAssign = hasRole(user, "supervisor", "admin");
  const isOwner = user?.id === c.customer_id;
  const isClosed = c.status === "closed";

  return (
    <div>
      {msg && <div className="alert success">{msg}</div>}
      {err && <div className="alert error">{err}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="tight"><span className="code">{c.complaint_code}</span> — {c.subject}</h2>
            <div className="muted" style={{ marginTop: 6 }}>
              <PriorityBadge priority={c.priority} /> &nbsp; <StatusBadge status={c.status} /> &nbsp;
              SLA due: {new Date(c.sla_due_at + "Z").toLocaleString()}
            </div>
          </div>
        </div>
        <p style={{ whiteSpace: "pre-wrap" }}>{c.description}</p>
        <hr style={{ border: 0, borderTop: "1px solid var(--border)", margin: "16px 0" }} />
        <div className="flex-row wrap" style={{ gap: 24 }}>
          <div><div className="muted">Customer</div><div>{c.customer?.name}</div></div>
          <div><div className="muted">Assigned to</div><div>{c.assigned_agent?.name || "— unassigned —"}</div></div>
          <div><div className="muted">Category</div><div>{c.category?.name}</div></div>
          <div><div className="muted">Created</div><div>{new Date(c.created_at + "Z").toLocaleString()}</div></div>
          {c.resolved_at && <div><div className="muted">Resolved</div><div>{new Date(c.resolved_at + "Z").toLocaleString()}</div></div>}
        </div>
        {c.resolution_notes && (
          <div className="alert success" style={{ marginTop: 12 }}>
            <strong>Resolution:</strong> {c.resolution_notes}
          </div>
        )}
      </div>

      <div className="two-col">
        <div>
          {/* Workflow controls */}
          {canEdit && !isClosed && (
            <div className="card">
              <h3 className="card-title">Update status</h3>
              <div className="filters">
                <select value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
                  <option value="">— New status —</option>
                  {STATUS_OPTIONS.filter((s) => s !== "open" && s !== c.status).map((s) => (
                    <option key={s} value={s}>{s.replace("_", " ")}</option>
                  ))}
                </select>
                <input placeholder="Note (optional)" value={statusNote} onChange={(e) => setStatusNote(e.target.value)} />
                <button className="btn" onClick={doStatus} disabled={!nextStatus}>Apply</button>
              </div>
            </div>
          )}

          {canAssign && !isClosed && (
            <div className="card">
              <h3 className="card-title">Assign agent</h3>
              <div className="filters">
                <select value={agentId} onChange={(e) => setAgentId(e.target.value)}>
                  <option value="">— Pick an agent —</option>
                  {agents.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.email})</option>)}
                </select>
                <button className="btn" onClick={doAssign} disabled={!agentId}>Assign</button>
              </div>
            </div>
          )}

          {canEdit && c.status !== "resolved" && c.status !== "closed" && (
            <div className="card">
              <h3 className="card-title">Add resolution</h3>
              <textarea value={resolution} onChange={(e) => setResolution(e.target.value)}
                placeholder="Describe the fix or outcome…" />
              <div className="spacer-12" />
              <button className="btn good" onClick={doResolve} disabled={resolution.trim().length < 4}>
                Mark as resolved
              </button>
            </div>
          )}

          {isOwner && c.status === "resolved" && (
            <div className="card">
              <h3 className="card-title">Not resolved?</h3>
              <p className="muted">If the issue persists, you can reopen this complaint.</p>
              <button className="btn warn" onClick={doReopen}>Reopen complaint</button>
            </div>
          )}

          {isOwner && (c.status === "resolved" || c.status === "closed") && (
            <div className="card">
              <h3 className="card-title">Rate the resolution</h3>
              {c.feedback ? (
                <div className="flex-row" style={{ gap: 14 }}>
                  <StarRating value={c.feedback.rating} readOnly />
                  {c.feedback.comments && <span className="muted">— {c.feedback.comments}</span>}
                </div>
              ) : (
                <>
                  <StarRating value={rating} onChange={setRating} />
                  <div className="spacer-12" />
                  <textarea placeholder="Comments (optional)" value={feedbackComments} onChange={(e) => setFeedbackComments(e.target.value)} />
                  <div className="spacer-12" />
                  <button className="btn" onClick={doFeedback} disabled={!rating}>Submit feedback</button>
                </>
              )}
            </div>
          )}

          {/* History timeline */}
          <div className="card">
            <h3 className="card-title">History</h3>
            <ul className="timeline">
              {(c.history || []).map((h) => (
                <li key={h.id}>
                  <time>{new Date(h.created_at + "Z").toLocaleString()}</time>
                  <div className="note">
                    <strong>{h.event.replace("_", " ")}</strong>
                    {h.old_value && <> — {h.old_value} → {h.new_value}</>}
                    {!h.old_value && h.new_value && <> — {h.new_value}</>}
                    {h.note && <div className="muted">{h.note}</div>}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div>
          {/* Attachments */}
          <div className="card">
            <h3 className="card-title">Attachments</h3>
            {(c.attachments || []).length === 0 && <div className="muted">No attachments yet.</div>}
            {(c.attachments || []).map((a) => (
              <div key={a.id} className="flex-row" style={{ justifyContent: "space-between", padding: "4px 0" }}>
                <span>{a.file_name} <span className="muted">({Math.round(a.size_bytes / 1024)} KB)</span></span>
                <button className="btn small secondary" onClick={() => downloadAttachment(a)}>Download</button>
              </div>
            ))}
            <div className="spacer-12" />
            <input type="file" onChange={(e) => setFile(e.target.files[0] || null)} />
            <div className="spacer-12" />
            <button className="btn" onClick={doUpload} disabled={!file}>Upload</button>
          </div>

          {c.feedback && (
            <div className="card">
              <h3 className="card-title">Customer feedback</h3>
              <StarRating value={c.feedback.rating} readOnly />
              {c.feedback.comments && <p>{c.feedback.comments}</p>}
              <small className="muted">Recorded: {new Date(c.feedback.created_at + "Z").toLocaleString()}</small>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
