// components/Navbar.jsx — top nav with role-aware links + notification bell
import React, { useEffect, useRef, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth, hasRole } from "../services/auth.jsx";
import { NotificationsService } from "../services/complaints.js";

export default function Navbar() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const popRef = useRef(null);

  useEffect(() => {
    if (!user) return;
    let active = true;
    async function tick() {
      try {
        const { unread } = await NotificationsService.unreadCount();
        if (active) setUnread(unread);
      } catch (_) {}
    }
    tick();
    const id = setInterval(tick, 15000);
    return () => { active = false; clearInterval(id); };
  }, [user]);

  useEffect(() => {
    function onDocClick(e) {
      if (popRef.current && !popRef.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  async function openBell() {
    setOpen((o) => !o);
    if (!open) {
      try {
        const list = await NotificationsService.list({ limit: 10 });
        setItems(list);
      } catch (_) {}
    }
  }

  async function markAllRead() {
    await NotificationsService.markRead(null);
    setUnread(0);
    setItems((arr) => arr.map((n) => ({ ...n, is_read: 1 })));
  }

  if (!user) return null;

  return (
    <header className="navbar">
      <Link to="/" className="brand">CCRTS</Link>
      <nav className="nav-links">
        <NavLink to="/" end>Dashboard</NavLink>
        <NavLink to="/complaints">Complaints</NavLink>
        {hasRole(user, "customer") && <NavLink to="/complaints/new">New complaint</NavLink>}
        {hasRole(user, "agent", "supervisor", "admin") && <NavLink to="/queue">Queue</NavLink>}
        {hasRole(user, "supervisor", "admin") && <NavLink to="/escalations">Escalations</NavLink>}
        {hasRole(user, "supervisor", "admin") && <NavLink to="/reports">Reports</NavLink>}
        {hasRole(user, "supervisor", "admin") && <NavLink to="/analytics">Analytics</NavLink>}
        {hasRole(user, "supervisor", "admin") && <NavLink to="/users">Users</NavLink>}
      </nav>
      <div className="nav-spacer" />
      <div className="nav-user" ref={popRef} style={{ position: "relative" }}>
        <button className="bell" onClick={openBell} aria-label="Notifications">
          {"\u{1F514}"}
          {unread > 0 && <span className="badge">{unread}</span>}
        </button>
        {open && (
          <div className="notif-pop">
            <div style={{ padding: "10px 14px", display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border)" }}>
              <strong>Notifications</strong>
              <button className="btn small secondary" onClick={markAllRead}>Mark all read</button>
            </div>
            {items.length === 0 && <div className="empty">No notifications</div>}
            {items.map((n) => (
              <div key={n.id} className={`notif ${n.is_read ? "" : "unread"}`}>
                <div className="title">{n.title}</div>
                <div className="msg">{n.message}</div>
                <time>{new Date(n.created_at + "Z").toLocaleString()}</time>
              </div>
            ))}
          </div>
        )}
        <small>{user.name} <span className="muted">({user.role})</span></small>
        <button className="btn small secondary" onClick={() => { logout(); nav("/login"); }}>
          Sign out
        </button>
      </div>
    </header>
  );
}
