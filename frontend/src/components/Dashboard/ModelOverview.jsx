import React from "react";
import { Link } from "react-router-dom";
import Badge from "../Common/Badge";

export default function ModelOverview({ models = [] }) {
  if (models.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-sm font-semibold text-gray-900 mb-4">Recent Models</h3>
        <div className="text-center py-6 text-sm text-gray-400">
          No models registered yet
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-900">Recent Models</h3>
        <Link
          to="/models"
          className="text-xs text-brand-600 hover:text-brand-800 font-medium"
        >
          View all
        </Link>
      </div>
      <div className="divide-y divide-gray-100">
        {models.slice(0, 5).map((model) => (
          <div
            key={model.id}
            className="px-6 py-3.5 hover:bg-gray-50 transition-colors"
          >
            <div className="flex items-center justify-between">
              <div className="flex-1 min-w-0">
                <Link
                  to={`/models/${model.id}`}
                  className="text-sm font-medium text-gray-900 hover:text-brand-600 truncate block"
                >
                  {model.name}
                </Link>
                <div className="flex items-center gap-2 mt-1">
                  {model.framework && (
                    <span className="text-xs text-gray-500">{model.framework}</span>
                  )}
                  {model.task_type && (
                    <span className="text-xs text-gray-400">/ {model.task_type}</span>
                  )}
                  <span className="text-xs text-gray-400">
                    {model.version_count || 0} version{model.version_count !== 1 ? "s" : ""}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-2 ml-4">
                {model.latest_stage && (
                  <Badge stage={model.latest_stage}>{model.latest_stage}</Badge>
                )}
                <span className="text-xs text-gray-400 whitespace-nowrap">
                  {new Date(model.updated_at || model.created_at).toLocaleDateString()}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
