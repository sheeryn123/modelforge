import client from "./client";

export const authApi = {
  login: (username, password) =>
    client.post("/auth/login", { username, password }),

  register: (data) => client.post("/auth/register", data),

  refresh: (refreshToken) =>
    client.post("/auth/refresh", { refresh_token: refreshToken }),

  getMe: () => client.get("/auth/me"),

  createApiKey: (data) => client.post("/auth/api-keys", data),

  listApiKeys: () => client.get("/auth/api-keys"),

  revokeApiKey: (keyId) => client.delete(`/auth/api-keys/${keyId}`),
};
