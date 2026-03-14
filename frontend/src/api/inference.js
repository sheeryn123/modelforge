import client from "./client";

export const inferenceApi = {
  predict: (deploymentName, data, params = {}) =>
    client.post(`/inference/${deploymentName}/predict`, { data, params }),

  batchPredict: (data) => client.post("/inference/batch", data),

  getBatchStatus: (jobId) => client.get(`/inference/batch/${jobId}`),
};
