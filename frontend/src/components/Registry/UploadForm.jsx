import React, { useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { modelsApi } from "../../api/models";
import toast from "react-hot-toast";

export default function UploadForm() {
  const { modelId } = useParams();
  const navigate = useNavigate();
  const [form, setForm] = useState({ version: "", framework: "sklearn", description: "" });
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) return toast.error("Please select a model file");

    const formData = new FormData();
    formData.append("version", form.version);
    formData.append("framework", form.framework);
    formData.append("description", form.description);
    formData.append("artifact", file);

    setUploading(true);
    try {
      await modelsApi.createVersion(modelId, formData);
      toast.success("Version uploaded successfully");
      navigate(`/models/${modelId}`);
    } catch (err) {
      toast.error(err.response?.data?.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="max-w-xl">
      <h2 className="text-lg font-semibold mb-6">Upload New Version</h2>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Version</label>
          <input
            type="text"
            placeholder="1.0.0"
            value={form.version}
            onChange={(e) => setForm({ ...form, version: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
            required
          />
        </div>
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
          <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
          <textarea
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
            rows={3}
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Model Artifact</label>
          <input
            type="file"
            onChange={(e) => setFile(e.target.files[0])}
            className="w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:bg-brand-50 file:text-brand-700 hover:file:bg-brand-100"
          />
        </div>
        <button
          type="submit"
          disabled={uploading}
          className="w-full py-2 px-4 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50"
        >
          {uploading ? "Uploading..." : "Upload Version"}
        </button>
      </form>
    </div>
  );
}
