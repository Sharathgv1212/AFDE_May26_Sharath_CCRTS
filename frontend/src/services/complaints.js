// services/complaints.js — complaint API calls
import { api } from "../api.js";

export const ComplaintsService = {
  list: (params) => api.get("/complaints", { params }).then((r) => r.data),
  get: (id) => api.get(`/complaints/${id}`).then((r) => r.data),
  getByCode: (code) => api.get(`/complaints/code/${code}`).then((r) => r.data),
  create: (payload) => api.post("/complaints", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/complaints/${id}`, payload).then((r) => r.data),
  assign: (id, agentId) =>
    api.post(`/complaints/${id}/assign`, { agent_id: agentId }).then((r) => r.data),
  changeStatus: (id, status, note) =>
    api.post(`/complaints/${id}/status`, { status, note }).then((r) => r.data),
  resolve: (id, notes) =>
    api.post(`/complaints/${id}/resolve`, { resolution_notes: notes }).then((r) => r.data),
  reopen: (id) => api.post(`/complaints/${id}/reopen`).then((r) => r.data),
  history: (id) => api.get(`/complaints/${id}/history`).then((r) => r.data),
  attachments: (id) => api.get(`/complaints/${id}/attachments`).then((r) => r.data),
  uploadAttachment: (id, file) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post(`/complaints/${id}/attachments`, fd, {
      headers: { "Content-Type": "multipart/form-data" },
    }).then((r) => r.data);
  },
  feedback: (id, rating, comments) =>
    api.post(`/complaints/${id}/feedback`, { rating, comments }).then((r) => r.data),
  checkSla: () => api.post("/complaints/check-sla").then((r) => r.data),
  search: (params) => api.get("/search/complaints", { params }).then((r) => r.data),
};

export const CategoriesService = {
  list: () => api.get("/categories").then((r) => r.data),
};

export const UsersService = {
  list: (params) => api.get("/users", { params }).then((r) => r.data),
  create: (payload) => api.post("/users", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/users/${id}`, payload).then((r) => r.data),
};

export const DashboardService = {
  stats: () => api.get("/dashboard/stats").then((r) => r.data),
  agents: () => api.get("/dashboard/agents").then((r) => r.data),
};

export const NotificationsService = {
  list: (params) => api.get("/notifications", { params }).then((r) => r.data),
  unreadCount: () => api.get("/notifications/unread-count").then((r) => r.data),
  markRead: (ids) => api.post("/notifications/mark-read", { ids: ids ?? null }).then((r) => r.data),
};

export const PRIORITY_OPTIONS = ["low", "medium", "high", "critical"];
export const STATUS_OPTIONS = [
  "open", "assigned", "in_progress", "pending_customer",
  "escalated", "resolved", "closed",
];
