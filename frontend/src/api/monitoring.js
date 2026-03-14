import client from "./client";

export const monitoringApi = {
  getPerformance: (deploymentId) =>
    client.get(`/monitoring/deployments/${deploymentId}/performance`),

  getTimeline: (deploymentId, windows = 24) =>
    client.get(`/monitoring/deployments/${deploymentId}/performance/timeline`, {
      params: { windows },
    }),

  getTrend: (deploymentId, metric) =>
    client.get(`/monitoring/deployments/${deploymentId}/performance/trend`, {
      params: { metric },
    }),

  createAlertRule: (data) => client.post("/monitoring/alert-rules", data),

  listAlerts: (params) => client.get("/monitoring/alerts", { params }),

  alertAction: (alertId, action) =>
    client.post(`/monitoring/alerts/${alertId}/action`, { action }),

  getAlertCounts: (deploymentId) =>
    client.get("/monitoring/alerts/counts", { params: { deployment_id: deploymentId } }),

  getDashboardStats: () => client.get("/dashboard/stats"),
  getRecentModels: () => client.get("/dashboard/recent-models"),
  getRecentRuns: () => client.get("/dashboard/recent-runs"),
  getDeploymentStatus: () => client.get("/dashboard/deployment-status"),
  getAlertSummary: () => client.get("/dashboard/alert-summary"),
};
