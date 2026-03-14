import { create } from "zustand";
import { experimentsApi } from "../api/experiments";

const useExperimentStore = create((set) => ({
  experiments: [],
  currentExperiment: null,
  runs: [],
  total: 0,
  isLoading: false,

  fetchExperiments: async (params = {}) => {
    set({ isLoading: true });
    try {
      const { data } = await experimentsApi.list(params);
      set({ experiments: data.items, total: data.total, isLoading: false });
    } catch (err) {
      set({ isLoading: false });
    }
  },

  fetchExperiment: async (id) => {
    set({ isLoading: true });
    try {
      const { data } = await experimentsApi.get(id);
      set({ currentExperiment: data, isLoading: false });
    } catch (err) {
      set({ isLoading: false });
    }
  },

  createExperiment: async (expData) => {
    const { data } = await experimentsApi.create(expData);
    set((s) => ({ experiments: [data, ...s.experiments] }));
    return data;
  },

  fetchRuns: async (experimentId, params = {}) => {
    const { data } = await experimentsApi.listRuns(experimentId, params);
    set({ runs: data.items });
  },

  compareRuns: async (runIds, metricKeys) => {
    const { data } = await experimentsApi.compareRuns(runIds, metricKeys);
    return data;
  },
}));

export default useExperimentStore;
