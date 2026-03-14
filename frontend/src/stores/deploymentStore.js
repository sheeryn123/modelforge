import { create } from "zustand";
import { deploymentsApi } from "../api/deployments";

const useDeploymentStore = create((set) => ({
  deployments: [],
  currentDeployment: null,
  total: 0,
  isLoading: false,

  fetchDeployments: async (params = {}) => {
    set({ isLoading: true });
    try {
      const { data } = await deploymentsApi.list(params);
      set({ deployments: data.items, total: data.total, isLoading: false });
    } catch {
      set({ isLoading: false });
    }
  },

  fetchDeployment: async (id) => {
    set({ isLoading: true });
    try {
      const { data } = await deploymentsApi.get(id);
      set({ currentDeployment: data, isLoading: false });
    } catch {
      set({ isLoading: false });
    }
  },

  createDeployment: async (depData) => {
    const { data } = await deploymentsApi.create(depData);
    set((s) => ({ deployments: [data, ...s.deployments] }));
    return data;
  },

  activateDeployment: async (id) => {
    const { data } = await deploymentsApi.activate(id);
    set((s) => ({
      deployments: s.deployments.map((d) => (d.id === id ? data : d)),
    }));
    return data;
  },

  deleteDeployment: async (id) => {
    await deploymentsApi.delete(id);
    set((s) => ({ deployments: s.deployments.filter((d) => d.id !== id) }));
  },
}));

export default useDeploymentStore;
