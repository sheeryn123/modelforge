import { create } from "zustand";
import { modelsApi } from "../api/models";

const useModelStore = create((set, get) => ({
  models: [],
  currentModel: null,
  versions: [],
  total: 0,
  page: 1,
  isLoading: false,
  error: null,

  fetchModels: async (params = {}) => {
    set({ isLoading: true });
    try {
      const { data } = await modelsApi.list(params);
      set({
        models: data.items,
        total: data.total,
        page: data.page,
        isLoading: false,
      });
    } catch (err) {
      set({ error: err.message, isLoading: false });
    }
  },

  fetchModel: async (id) => {
    set({ isLoading: true });
    try {
      const { data } = await modelsApi.get(id);
      set({ currentModel: data, isLoading: false });
    } catch (err) {
      set({ error: err.message, isLoading: false });
    }
  },

  createModel: async (modelData) => {
    const { data } = await modelsApi.create(modelData);
    set((state) => ({ models: [data, ...state.models] }));
    return data;
  },

  updateModel: async (id, updates) => {
    const { data } = await modelsApi.update(id, updates);
    set((state) => ({
      models: state.models.map((m) => (m.id === id ? data : m)),
      currentModel: state.currentModel?.id === id ? data : state.currentModel,
    }));
    return data;
  },

  deleteModel: async (id) => {
    await modelsApi.delete(id);
    set((state) => ({
      models: state.models.filter((m) => m.id !== id),
      currentModel: state.currentModel?.id === id ? null : state.currentModel,
    }));
  },

  fetchVersions: async (modelId) => {
    const { data } = await modelsApi.listVersions(modelId);
    set({ versions: data.items });
  },

  transitionStage: async (modelId, versionId, newStage) => {
    const { data } = await modelsApi.transitionStage(modelId, versionId, newStage);
    set((state) => ({
      versions: state.versions.map((v) => (v.id === versionId ? data : v)),
    }));
    return data;
  },
}));

export default useModelStore;
