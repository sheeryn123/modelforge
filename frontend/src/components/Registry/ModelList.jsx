import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import useModelStore from "../../stores/modelStore";
import Badge from "../Common/Badge";
import LoadingSpinner from "../Common/LoadingSpinner";
import EmptyState from "../Common/EmptyState";

export default function ModelList() {
  const { models, total, isLoading, fetchModels } = useModelStore();
  const [search, setSearch] = useState("");
  const [framework, setFramework] = useState("");

  useEffect(() => {
    fetchModels({ search, framework: framework || undefined, page: 1, page_size: 20 });
  }, [search, framework, fetchModels]);

  if (isLoading) return <LoadingSpinner className="py-12" />;

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <input
          type="text"
          placeholder="Search models..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 rounded-lg border border-gray-300 px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        />
        <select
          value={framework}
          onChange={(e) => setFramework(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
        >
          <option value="">All Frameworks</option>
          <option value="pytorch">PyTorch</option>
          <option value="onnx">ONNX</option>
          <option value="sklearn">scikit-learn</option>
          <option value="tensorflow">TensorFlow</option>
        </select>
      </div>

      {models.length === 0 ? (
        <EmptyState
          title="No models found"
          message="Register your first model to get started."
          action={
            <Link to="/models/new" className="inline-flex items-center px-4 py-2 bg-brand-600 text-white rounded-lg text-sm hover:bg-brand-700">
              Register Model
            </Link>
          }
        />
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Name</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Framework</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Task</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Versions</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Tags</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Updated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {models.map((model) => (
                <tr key={model.id} className="hover:bg-gray-50">
                  <td className="px-6 py-4">
                    <Link to={`/models/${model.id}`} className="text-sm font-medium text-brand-600 hover:text-brand-800">
                      {model.name}
                    </Link>
                    {model.description && (
                      <p className="text-xs text-gray-500 mt-0.5 truncate max-w-xs">{model.description}</p>
                    )}
                  </td>
                  <td className="px-6 py-4"><Badge>{model.framework || "N/A"}</Badge></td>
                  <td className="px-6 py-4 text-sm text-gray-600">{model.task_type || "-"}</td>
                  <td className="px-6 py-4 text-sm text-gray-600">{model.version_count}</td>
                  <td className="px-6 py-4">
                    <div className="flex flex-wrap gap-1">
                      {(model.tags || []).slice(0, 3).map((tag) => (
                        <Badge key={tag} variant="purple">{tag}</Badge>
                      ))}
                    </div>
                  </td>
                  <td className="px-6 py-4 text-xs text-gray-500">
                    {new Date(model.updated_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="px-6 py-3 bg-gray-50 text-xs text-gray-500">
            Showing {models.length} of {total} models
          </div>
        </div>
      )}
    </div>
  );
}
