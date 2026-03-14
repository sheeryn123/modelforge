import React, { useMemo } from "react";
import { Link } from "react-router-dom";
import Badge from "../Common/Badge";

const STATUS_PRIORITY = { active: 0, deploying: 1, pending: 2, stopped: 3, failed: 4 };

export default function DeploymentStatus({ deployments = [] }) {
  const sortedDeployments = useMemo(() => {
    return [...deployments].sort(
      (a, b) =>
        (STATUS_PRIORITY[a.status] ?? 99) - (STATUS_PRIORITY[b.status] ?? 99)
    );
  }, [deployments]);

  const statusCounts = useMemo(() => {
    const counts = {};
    deployments.forEach((d) => {
      counts[d.status] = (counts[d.status] || 0) + 1;
    });
    return counts;
  }, [deployments]);

  // Health bar proportions
  const healthBarSegments = useMemo(() => {
    const total = deployments.length || 1;
    return [
      { status: "active", count: statusCounts.active || 0, color: "bg-green-500" },
      { status: "deploying", count: statusCounts.deploying || 0, color: "bg-blue-500" },
      { status: "pending", count: statusCounts.pending || 0, color: "bg-yellow-500" },
      { status: "stopped", count: statusCounts.stopped || 0, color: "bg-gray-400" },
      { status: "failed", count: statusCounts.failed || 0, color: "bg-red-500" },
    ]
      .filter((s) => s.count > 0)
      .map((s) => ({ ...s, pct: (s.count / total) * 100 }));
  }, [deployments.length, statusCounts]);

  if (deployments.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-sm font-semibold text-gray-900 mb-4">Deployment Status</h3>
        <div className="text-center py-6 text-sm text-gray-400">
          No deployments created yet
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-900">Deployment Status</h3>
        <Link
          to="/deployments"
          className="text-xs text-brand-600 hover:text-brand-800 font-medium"
        >
          Manage
        </Link>
      </div>

      {/* Health bar */}
      <div className="px-6 py-3">
        <div className="flex items-center gap-1 h-2 rounded-full overflow-hidden bg-gray-100">
          {healthBarSegments.map((seg) => (
            <div
              key={seg.status}
              className={`h-full ${seg.color} transition-all`}
              style={{ width: `${seg.pct}%` }}
              title={`${seg.status}: ${seg.count}`}
            />
          ))}
        </div>
        <div className="flex items-center gap-4 mt-2">
          {healthBarSegments.map((seg) => (
            <div key={seg.status} className="flex items-center gap-1.5">
              <div className={`w-2 h-2 rounded-full ${seg.color}`} />
              <span className="text-xs text-gray-500 capitalize">
                {seg.status} ({seg.count})
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Deployment list */}
      <div className="divide-y divide-gray-100">
        {sortedDeployments.slice(0, 5).map((dep) => (
          <div
            key={dep.id}
            className="px-6 py-3.5 hover:bg-gray-50 transition-colors"
          >
            <div className="flex items-center justify-between">
              <div className="flex-1 min-w-0">
                <Link
                  to={`/deployments`}
                  className="text-sm font-medium text-gray-900 hover:text-brand-600 truncate block"
                >
                  {dep.name}
                </Link>
                <div className="flex items-center gap-2 mt-1">
                  <span className="text-xs text-gray-500">
                    {dep.model_name || "Model"}
                  </span>
                  {dep.model_version && (
                    <span className="text-xs text-gray-400 font-mono">
                      v{dep.model_version}
                    </span>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-3 ml-4">
                {dep.request_count != null && (
                  <div className="text-right">
                    <p className="text-xs text-gray-500">Requests</p>
                    <p className="text-sm font-medium text-gray-700">
                      {dep.request_count.toLocaleString()}
                    </p>
                  </div>
                )}
                {dep.avg_latency_ms != null && (
                  <div className="text-right">
                    <p className="text-xs text-gray-500">Latency</p>
                    <p className="text-sm font-medium text-gray-700">
                      {dep.avg_latency_ms.toFixed(0)}ms
                    </p>
                  </div>
                )}
                <Badge
                  variant={
                    dep.status === "active"
                      ? "green"
                      : dep.status === "failed"
                      ? "red"
                      : dep.status === "pending" || dep.status === "deploying"
                      ? "yellow"
                      : "gray"
                  }
                >
                  {dep.status}
                </Badge>
              </div>
            </div>
          </div>
        ))}
      </div>

      {deployments.length > 5 && (
        <div className="px-6 py-3 bg-gray-50 text-center">
          <Link
            to="/deployments"
            className="text-xs text-brand-600 hover:text-brand-800 font-medium"
          >
            View all {deployments.length} deployments
          </Link>
        </div>
      )}
    </div>
  );
}
