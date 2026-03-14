import client from "./client";

export const experimentsApi = {
  list: (params) => client.get("/experiments", { params }),
  get: (id) => client.get(`/experiments/${id}`),
  create: (data) => client.post("/experiments", data),
  update: (id, data) => client.patch(`/experiments/${id}`, data),

  listRuns: (experimentId, params) =>
    client.get(`/experiments/${experimentId}/runs`, { params }),
  getRun: (runId) => client.get(`/experiments/runs/${runId}`),
  startRun: (experimentId, data) =>
    client.post(`/experiments/${experimentId}/runs`, data),
  endRun: (runId, status) =>
    client.post(`/experiments/runs/${runId}/end`, { status }),

  logMetrics: (runId, metrics) =>
    client.post(`/experiments/runs/${runId}/metrics`, { metrics }),
  logParams: (runId, params) =>
    client.post(`/experiments/runs/${runId}/params`, { params }),

  compareRuns: (runIds, metricKeys) =>
    client.post("/experiments/compare", { run_ids: runIds, metric_keys: metricKeys }),

  getMetricHistory: (runId, metricKey) =>
    client.get(`/experiments/runs/${runId}/metrics/${metricKey}/history`),
};
