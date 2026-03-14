import client from "./client";

export const modelsApi = {
  list: (params) => client.get("/models", { params }),
  get: (id) => client.get(`/models/${id}`),
  create: (data) => client.post("/models", data),
  update: (id, data) => client.patch(`/models/${id}`, data),
  delete: (id) => client.delete(`/models/${id}`),

  listVersions: (modelId) => client.get(`/models/${modelId}/versions`),
  getVersion: (modelId, versionId) =>
    client.get(`/models/${modelId}/versions/${versionId}`),
  createVersion: (modelId, formData) =>
    client.post(`/models/${modelId}/versions`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    }),
  transitionStage: (modelId, versionId, newStage) =>
    client.post(`/models/${modelId}/versions/${versionId}/stage`, {
      new_stage: newStage,
    }),
  getNextVersion: (modelId, bumpType = "patch") =>
    client.get(`/models/${modelId}/next-version`, { params: { bump_type: bumpType } }),
};
