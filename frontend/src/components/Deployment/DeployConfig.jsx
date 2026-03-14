import React, { useState, useEffect } from "react";
import useModelStore from "../../stores/modelStore";
import useDeploymentStore from "../../stores/deploymentStore";
import Button from "../Common/Button";
import toast from "react-hot-toast";

const DEFAULT_CONFIG = {
  name: "",
  description: "",
  model_id: "",
  version_id: "",
  resource_config: {
    cpu: "0.5",
    memory_mb: 512,
    replicas: 1,
    max_replicas: 3,
    gpu: false,
  },
  auto_scale: false,
  health_check_interval: 30,
  timeout_seconds: 60,
};

export default function DeployConfig({ onSuccess, existingDeployment }) {
  const { models, fetchModels } = useModelStore();
  const { versions, fetchVersions } = useModelStore();
  const { createDeployment } = useDeploymentStore();

  const [form, setForm] = useState(existingDeployment || DEFAULT_CONFIG);
  const [modelVersions, setModelVersions] = useState([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errors, setErrors] = useState({});

  useEffect(() => {
    fetchModels({ page_size: 100 });
  }, [fetchModels]);

  useEffect(() => {
    if (form.model_id) {
      fetchVersions(form.model_id).then(() => {
        // Versions will be updated in the store
      });
    }
  }, [form.model_id, fetchVersions]);

  // Keep local model versions in sync
  useEffect(() => {
    setModelVersions(versions);
  }, [versions]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setErrors((prev) => ({ ...prev, [name]: null }));

    if (name.startsWith("resource_config.")) {
      const key = name.replace("resource_config.", "");
      setForm((prev) => ({
        ...prev,
        resource_config: {
          ...prev.resource_config,
          [key]: type === "checkbox" ? checked : type === "number" ? Number(value) : value,
        },
      }));
    } else {
      setForm((prev) => ({
        ...prev,
        [name]: type === "checkbox" ? checked : value,
      }));
    }
  };

  const validate = () => {
    const errs = {};
    if (!form.name.trim()) errs.name = "Deployment name is required";
    if (!/^[a-z0-9][a-z0-9-]*[a-z0-9]$/.test(form.name) && form.name.length > 1) {
      errs.name = "Name must be lowercase alphanumeric with hyphens";
    }
    if (!form.model_id) errs.model_id = "Select a model";
    if (!form.version_id) errs.version_id = "Select a version";
    setErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      await createDeployment({
        name: form.name,
        description: form.description,
        model_id: form.model_id,
        version_id: form.version_id,
        resource_config: {
          cpu: form.resource_config.cpu,
          memory_mb: Number(form.resource_config.memory_mb),
          replicas: Number(form.resource_config.replicas),
          max_replicas: Number(form.resource_config.max_replicas),
          gpu: form.resource_config.gpu,
        },
        auto_scale: form.auto_scale,
        health_check_interval: Number(form.health_check_interval),
        timeout_seconds: Number(form.timeout_seconds),
      });
      toast.success("Deployment created successfully");
      if (onSuccess) onSuccess();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create deployment");
    } finally {
      setIsSubmitting(false);
    }
  };

  const fieldClasses = (name) =>
    `w-full rounded-lg border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 ${
      errors[name] ? "border-red-300" : "border-gray-300"
    }`;

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      {/* Basic info */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Deployment Name
          </label>
          <input
            name="name"
            type="text"
            value={form.name}
            onChange={handleChange}
            className={fieldClasses("name")}
            placeholder="my-model-v1"
          />
          {errors.name && <p className="mt-1 text-xs text-red-600">{errors.name}</p>}
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Description
          </label>
          <input
            name="description"
            type="text"
            value={form.description}
            onChange={handleChange}
            className={fieldClasses("description")}
            placeholder="Production deployment for..."
          />
        </div>
      </div>

      {/* Model and version selection */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Model</label>
          <select
            name="model_id"
            value={form.model_id}
            onChange={handleChange}
            className={fieldClasses("model_id")}
          >
            <option value="">Select a model</option>
            {models.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
          {errors.model_id && (
            <p className="mt-1 text-xs text-red-600">{errors.model_id}</p>
          )}
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Version</label>
          <select
            name="version_id"
            value={form.version_id}
            onChange={handleChange}
            className={fieldClasses("version_id")}
            disabled={!form.model_id}
          >
            <option value="">Select a version</option>
            {modelVersions.map((v) => (
              <option key={v.id} value={v.id}>
                {v.version} ({v.stage})
              </option>
            ))}
          </select>
          {errors.version_id && (
            <p className="mt-1 text-xs text-red-600">{errors.version_id}</p>
          )}
        </div>
      </div>

      {/* Resource configuration */}
      <div className="border-t border-gray-200 pt-4">
        <h4 className="text-sm font-medium text-gray-900 mb-3">Resource Configuration</h4>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs text-gray-600 mb-1">CPU Cores</label>
            <input
              name="resource_config.cpu"
              type="text"
              value={form.resource_config.cpu}
              onChange={handleChange}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-600 mb-1">Memory (MB)</label>
            <input
              name="resource_config.memory_mb"
              type="number"
              value={form.resource_config.memory_mb}
              onChange={handleChange}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              min={128}
              step={128}
            />
          </div>
          <div>
            <label className="block text-xs text-gray-600 mb-1">Replicas</label>
            <input
              name="resource_config.replicas"
              type="number"
              value={form.resource_config.replicas}
              onChange={handleChange}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              min={1}
              max={10}
            />
          </div>
          <div>
            <label className="block text-xs text-gray-600 mb-1">Max Replicas</label>
            <input
              name="resource_config.max_replicas"
              type="number"
              value={form.resource_config.max_replicas}
              onChange={handleChange}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              min={1}
              max={20}
            />
          </div>
        </div>

        <div className="flex items-center gap-6 mt-4">
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input
              name="resource_config.gpu"
              type="checkbox"
              checked={form.resource_config.gpu}
              onChange={handleChange}
              className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
            />
            GPU Enabled
          </label>
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input
              name="auto_scale"
              type="checkbox"
              checked={form.auto_scale}
              onChange={handleChange}
              className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
            />
            Auto-scaling
          </label>
        </div>
      </div>

      {/* Advanced settings */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs text-gray-600 mb-1">
            Health Check Interval (s)
          </label>
          <input
            name="health_check_interval"
            type="number"
            value={form.health_check_interval}
            onChange={handleChange}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
            min={5}
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">
            Inference Timeout (s)
          </label>
          <input
            name="timeout_seconds"
            type="number"
            value={form.timeout_seconds}
            onChange={handleChange}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
            min={5}
          />
        </div>
      </div>

      <div className="pt-2">
        <Button type="submit" variant="primary" fullWidth loading={isSubmitting}>
          {isSubmitting ? "Creating..." : "Create Deployment"}
        </Button>
      </div>
    </form>
  );
}
