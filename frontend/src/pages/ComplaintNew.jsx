// pages/ComplaintNew.jsx — registration form
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CategoriesService, ComplaintsService, PRIORITY_OPTIONS } from "../services/complaints.js";

export default function ComplaintNew() {
  const nav = useNavigate();
  const [cats, setCats] = useState([]);
  const [form, setForm] = useState({ subject: "", description: "", category_id: "", priority: "medium" });
  const [files, setFiles] = useState([]);
  const [err, setErr] = useState("");
  const [fields, setFields] = useState({});
  const [busy, setBusy] = useState(false);

  useEffect(() => { CategoriesService.list().then(setCats).catch(() => {}); }, []);

  function set(k) { return (e) => setForm({ ...form, [k]: e.target.value }); }

  async function onSubmit(e) {
    e.preventDefault();
    setErr(""); setFields({}); setBusy(true);
    try {
      const created = await ComplaintsService.create({
        ...form,
        category_id: parseInt(form.category_id, 10),
      });
      // Upload attachments after creation
      for (const f of files) {
        await ComplaintsService.uploadAttachment(created.id, f);
      }
      nav(`/complaints/${created.id}`);
    } catch (ex) {
      setErr(ex.detail || "Could not register complaint");
      setFields(ex.fieldErrors || {});
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card" style={{ maxWidth: 720, margin: "0 auto" }}>
      <h2 className="card-title">Register a new complaint</h2>
      {err && <div className="alert error">{err}</div>}
      <form onSubmit={onSubmit}>
        <div className="field">
          <label>Subject</label>
          <input required minLength={4} value={form.subject} onChange={set("subject")} />
          {fields.subject && <div className="field-error">{fields.subject}</div>}
        </div>
        <div className="field">
          <label>Category</label>
          <select required value={form.category_id} onChange={set("category_id")}>
            <option value="">— Select category —</option>
            {cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          {fields.category_id && <div className="field-error">{fields.category_id}</div>}
        </div>
        <div className="field">
          <label>Priority</label>
          <select value={form.priority} onChange={set("priority")}>
            {PRIORITY_OPTIONS.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        <div className="field">
          <label>Description</label>
          <textarea required minLength={10} value={form.description} onChange={set("description")} />
          {fields.description && <div className="field-error">{fields.description}</div>}
        </div>
        <div className="field">
          <label>Attachments (optional)</label>
          <input type="file" multiple onChange={(e) => setFiles([...e.target.files])} />
          <div className="muted" style={{ fontSize: "0.78rem", marginTop: 4 }}>
            Up to 5 MB each. Allowed: png, jpg, jpeg, gif, pdf, txt, log, csv, doc, docx
          </div>
        </div>
        <button className="btn" disabled={busy}>{busy ? "Submitting…" : "Submit complaint"}</button>
      </form>
    </div>
  );
}
