import React, { useMemo } from "react";
import { Link } from "react-router-dom";
import Badge from "../Common/Badge";

const DRIFT_THRESHOLD = 0.1;

export default function DriftSummary({ driftData = [], threshold = DRIFT_THRESHOLD }) {
  // Process drift data for each deployment
  const deploymentDrift = useMemo(() => {
    return driftData.map((entry) => {
      const overallDrift = entry.drift_score ?? entry.overall_drift ?? 0;
      const featureCount = entry.feature_count ?? entry.features?.length ?? 0;
      const driftedFeatures =
        entry.drifted_feature_count ??
        (entry.features || []).filter(
          (f) => (f.drift_score ?? f.score ?? 0) >= threshold
        ).length;

      let status;
      if (overallDrift >= threshold) status = "drifted";
      else if (overallDrift >= threshold * 0.7) status = "warning";
      else status = "stable";

      return {
        deploymentId: entry.deployment_id,
        deploymentName: entry.deployment_name || entry.name || "Unknown",
        modelName: entry.model_name,
        overallDrift,
        featureCount,
        driftedFeatures,
        status,
        lastChecked: entry.checked_at || entry.timestamp,
      };
    });
  }, [driftData, threshold]);

  // Summary counts
  const summary = useMemo(() => {
    const counts = { stable: 0, warning: 0, drifted: 0, total: deploymentDrift.length };
    deploymentDrift.forEach((d) => {
      counts[d.status]++;
    });
    return counts;
  }, [deploymentDrift]);

  const getStatusIcon = (status) => {
    switch (status) {
      case "stable":
        return (
          <div className="w-8 h-8 rounded-full bg-green-100 flex items-center justify-center">
            <svg className="w-4 h-4 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          </div>
        );
      case "warning":
        return (
          <div className="w-8 h-8 rounded-full bg-yellow-100 flex items-center justify-center">
            <svg className="w-4 h-4 text-yellow-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
          </div>
        );
      case "drifted":
        return (
          <div className="w-8 h-8 rounded-full bg-red-100 flex items-center justify-center">
            <svg className="w-4 h-4 text-red-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </div>
        );
      default:
        return null;
    }
  };

  if (deploymentDrift.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-sm font-semibold text-gray-900 mb-4">Drift Summary</h3>
        <div className="text-center py-6 text-sm text-gray-400">
          No drift monitoring data available
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-900">Drift Summary</h3>
        <Link
          to="/monitoring"
          className="text-xs text-brand-600 hover:text-brand-800 font-medium"
        >
          Details
        </Link>
      </div>

      {/* Summary badges */}
      <div className="px-6 py-3 flex items-center gap-4 border-b border-gray-100">
        {summary.drifted > 0 && (
          <Badge variant="red">{summary.drifted} drifted</Badge>
        )}
        {summary.warning > 0 && (
          <Badge variant="yellow">{summary.warning} warning</Badge>
        )}
        <Badge variant="green">{summary.stable} stable</Badge>
        <span className="text-xs text-gray-400 ml-auto">
          {summary.total} monitored deployment{summary.total !== 1 ? "s" : ""}
        </span>
      </div>

      {/* Deployment drift list */}
      <div className="divide-y divide-gray-100">
        {deploymentDrift.map((dep) => (
          <div
            key={dep.deploymentId || dep.deploymentName}
            className="px-6 py-3.5 hover:bg-gray-50 transition-colors"
          >
            <div className="flex items-center gap-4">
              {getStatusIcon(dep.status)}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-900 truncate">
                  {dep.deploymentName}
                </p>
                <div className="flex items-center gap-3 mt-0.5">
                  {dep.modelName && (
                    <span className="text-xs text-gray-500">{dep.modelName}</span>
                  )}
                  <span className="text-xs text-gray-400">
                    {dep.driftedFeatures} / {dep.featureCount} features drifted
                  </span>
                </div>
              </div>
              <div className="text-right">
                <p className="text-sm font-mono font-bold text-gray-900">
                  {dep.overallDrift.toFixed(4)}
                </p>
                <p className="text-xs text-gray-400">
                  {dep.lastChecked
                    ? new Date(dep.lastChecked).toLocaleTimeString()
                    : ""}
                </p>
              </div>
              <Badge
                variant={
                  dep.status === "drifted"
                    ? "red"
                    : dep.status === "warning"
                    ? "yellow"
                    : "green"
                }
              >
                {dep.status}
              </Badge>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
