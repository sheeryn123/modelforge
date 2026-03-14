import client from "./client";

export const deploymentsApi = {
  list: (params) => client.get("/deployments", { params }),
  get: (id) => client.get(`/deployments/${id}`),
  create: (data) => client.post("/deployments", data),
  update: (id, data) => client.patch(`/deployments/${id}`, data),
  activate: (id) => client.post(`/deployments/${id}/activate`),
  delete: (id) => client.delete(`/deployments/${id}`),
};
