import React, { useEffect } from "react";
import useModelStore from "../../stores/modelStore";
import Badge from "../Common/Badge";
import toast from "react-hot-toast";

export default function VersionHistory({ modelId }) {
  const { versions, fetchVersions, transitionStage } = useModelStore();

  useEffect(() => {
    fetchVersions(modelId);
  }, [modelId, fetchVersions]);

  const handleStageChange = async (versionId, newStage) => {
    try {
      await transitionStage(modelId, versionId, newStage);
      toast.success(`Transitioned to ${newStage}`);
      fetchVersions(modelId);
    } catch (err) {
      toast.error(err.response?.data?.message || "Stage transition failed");
    }
  };

  const formatSize = (bytes) => {
    if (!bytes) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200">
        <h3 className="text-lg font-medium">Version History</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Version</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Stage</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Framework</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Size</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Created</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {versions.map((v) => (
              <tr key={v.id} className="hover:bg-gray-50">
                <td className="px-6 py-4 text-sm font-mono font-medium">{v.version}</td>
                <td className="px-6 py-4"><Badge stage={v.stage}>{v.stage}</Badge></td>
                <td className="px-6 py-4 text-sm text-gray-600">{v.framework}</td>
                <td className="px-6 py-4 text-sm text-gray-600">{formatSize(v.artifact_size_bytes)}</td>
                <td className="px-6 py-4 text-xs text-gray-500">{new Date(v.created_at).toLocaleDateString()}</td>
                <td className="px-6 py-4">
                  <div className="flex gap-1">
                    {v.stage === "development" && (
                      <button onClick={() => handleStageChange(v.id, "staging")} className="text-xs px-2 py-1 bg-yellow-50 text-yellow-700 rounded hover:bg-yellow-100">
                        Promote to Staging
                      </button>
                    )}
                    {v.stage === "staging" && (
                      <button onClick={() => handleStageChange(v.id, "production")} className="text-xs px-2 py-1 bg-green-50 text-green-700 rounded hover:bg-green-100">
                        Promote to Production
                      </button>
                    )}
                    {v.stage !== "archived" && (
                      <button onClick={() => handleStageChange(v.id, "archived")} className="text-xs px-2 py-1 bg-gray-50 text-gray-500 rounded hover:bg-gray-100">
                        Archive
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {versions.length === 0 && (
          <div className="text-center py-8 text-sm text-gray-500">No versions yet</div>
        )}
      </div>
    </div>
  );
}
