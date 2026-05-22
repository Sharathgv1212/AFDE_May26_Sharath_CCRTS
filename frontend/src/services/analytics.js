// services/analytics.js -- Phase 2 ETL analytics endpoints
import { api } from "../api.js";

export const AnalyticsService = {
  summary:           () => api.get("/analytics/summary").then((r) => r.data),
  slaBreaches:       () => api.get("/analytics/sla-breaches").then((r) => r.data),
  categoryTrends:    () => api.get("/analytics/category-trends").then((r) => r.data),
  resolutionTrends:  () => api.get("/analytics/resolution-trends").then((r) => r.data),
  agentPerformance:  () => api.get("/analytics/agent-performance").then((r) => r.data),
  runs:              () => api.get("/analytics/runs").then((r) => r.data),
  refresh:           () => api.post("/analytics/refresh").then((r) => r.data),
};
