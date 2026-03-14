import React, { useState } from "react";
import { Routes, Route, Link, useNavigate } from "react-router-dom";
import ModelList from "../components/Registry/ModelList";
import ModelDetail from "../components/Registry/ModelDetail";
import UploadForm from "../components/Registry/UploadForm";
import Modal from "../components/Common/Modal";
import Button from "../components/Common/Button";
import useModelStore from "../stores/modelStore";
import toast from "react-hot-toast";
import ErrorBoundary from "../components/Common/ErrorBoundary";

function CreateModelForm({ onSuccess }) {
  const { createModel } = useModelStore();
  const [form, setForm] = useState({
    name: "",
    description: "",
    framework: "sklearn",
    task_type: "classification",
    tags: "",
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      toast.error("Model name is required");
      return;
    }
    setIsSubmitting(true);
    try {
      const model = await createModel({
        name: form.name,
        description: form.description,
        framework: form.framework,
        task_type: form.task_type,
        tags: form.tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
      toast.success("Model created");
      onSuccess(model);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create model");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
        <input
          type="text"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          placeholder="my-model"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
        <textarea
          value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          rows={2}
          placeholder="Model description..."
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Framework</label>
          <select
            value={form.framework}
            onChange={(e) => setForm({ ...form, framework: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          >
            <option value="sklearn">scikit-learn</option>
            <option value="pytorch">PyTorch</option>
            <option value="onnx">ONNX</option>
            <option value="tensorflow">TensorFlow</option>
            <option value="custom">Custom</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Task Type</label>
          <select
            value={form.task_type}
            onChange={(e) => setForm({ ...form, task_type: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          >
            <option value="classification">Classification</option>
            <option value="regression">Regression</option>
            <option value="clustering">Clustering</option>
            <option value="nlp">NLP</option>
            <option value="computer_vision">Computer Vision</option>
            <option value="other">Other</option>
          </select>
        </div>
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Tags</label>
        <input
          type="text"
          value={form.tags}
          onChange={(e) => setForm({ ...form, tags: e.target.value })}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          placeholder="tag1, tag2, tag3"
        />
      </div>
      <Button type="submit" variant="primary" fullWidth loading={isSubmitting}>
        Create Model
      </Button>
    </form>
  );
}

function ModelsIndex() {
  const [showCreate, setShowCreate] = useState(false);
  const navigate = useNavigate();

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Models</h1>
          <p className="text-sm text-gray-500 mt-1">
            Manage your ML model registry
          </p>
        </div>
        <Button variant="primary" onClick={() => setShowCreate(true)}>
          Register Model
        </Button>
      </div>

      <ModelList />

      <Modal
        isOpen={showCreate}
        onClose={() => setShowCreate(false)}
        title="Register New Model"
        size="md"
      >
        <CreateModelForm
          onSuccess={(model) => {
            setShowCreate(false);
            navigate(`/models/${model.id}`);
          }}
        />
      </Modal>
    </div>
  );
}

export default function ModelsPage() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route index element={<ModelsIndex />} />
        <Route path=":modelId" element={<ModelDetail />} />
        <Route path=":modelId/upload" element={<UploadForm />} />
        <Route path="new" element={<ModelsIndex />} />
      </Routes>
    </ErrorBoundary>
  );
}
