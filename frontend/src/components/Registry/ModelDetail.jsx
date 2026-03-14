import React, { useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import useModelStore from "../../stores/modelStore";
import Badge from "../Common/Badge";
import LoadingSpinner from "../Common/LoadingSpinner";
import VersionHistory from "./VersionHistory";

export default function ModelDetail() {
  const { modelId } = useParams();
  const { currentModel, isLoading, fetchModel } = useModelStore();

  useEffect(() => {
    if (modelId) fetchModel(modelId);
  }, [modelId, fetchModel]);

  if (isLoading || !currentModel) return <LoadingSpinner className="py-12" />;

  const m = currentModel;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/models" className="text-sm text-gray-500 hover:text-gray-700">Models</Link>
          <span className="mx-2 text-gray-400">/</span>
          <span className="text-sm font-medium text-gray-900">{m.name}</span>
        </div>
        <div className="flex gap-2">
          <Link
            to={`/models/${m.id}/upload`}
            className="px-4 py-2 bg-brand-600 text-white rounded-lg text-sm hover:bg-brand-700"
          >
            Upload Version
          </Link>
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">{m.name}</h2>
            <p className="text-sm text-gray-500 mt-1">{m.description || "No description"}</p>
          </div>
          <div className="flex gap-2">
            {m.framework && <Badge>{m.framework}</Badge>}
            {m.task_type && <Badge variant="blue">{m.task_type}</Badge>}
          </div>
        </div>

        <div className="grid grid-cols-4 gap-4 mt-6 pt-6 border-t border-gray-100">
          <div>
            <p className="text-xs text-gray-500">Versions</p>
            <p className="text-lg font-semibold">{m.version_count}</p>
          </div>
          <div>
            <p className="text-xs text-gray-500">Created</p>
            <p className="text-sm">{new Date(m.created_at).toLocaleDateString()}</p>
          </div>
          <div>
            <p className="text-xs text-gray-500">Tags</p>
            <div className="flex flex-wrap gap-1 mt-1">
              {(m.tags || []).map((t) => <Badge key={t} variant="purple">{t}</Badge>)}
            </div>
          </div>
          <div>
            <p className="text-xs text-gray-500">Owner</p>
            <p className="text-sm">{m.owner_id || "Unassigned"}</p>
          </div>
        </div>
      </div>

      <VersionHistory modelId={m.id} />
    </div>
  );
}
