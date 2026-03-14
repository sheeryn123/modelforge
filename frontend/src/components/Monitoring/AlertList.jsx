import React, { useState, useEffect, useMemo } from "react";
import { monitoringApi } from "../../api/monitoring";
import Badge from "../Common/Badge";
import LoadingSpinner from "../Common/LoadingSpinner";
import Button from "../Common/Button";
import toast from "react-hot-toast";

const SEVERITY_ORDER = { critical: 0, warning: 1, info: 2 };
const SEVERITY_COLORS = { critical: "red", warning: "yellow", info: "blue" };

export default function AlertList({ deploymentId }) {
  const [alerts, setAlerts] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [filter, setFilter] = useState("all"); // all, active, acknowledged, resolved
  const [severityFilter, setSeverityFilter] = useState("all");

  const fetchAlerts = async () => {
    setIsLoading(true);
    try {
      const params = {};
      if (deploymentId) params.deployment_id = deploymentId;
      if (filter !== "all") params.status = filter;
      if (severityFilter !== "all") params.severity = severityFilter;
      const { data } = await monitoringApi.listAlerts(params);
      setAlerts(data.items || data);
    } catch (err) {
      console.error("Failed to fetch alerts:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [deploymentId, filter, severityFilter]);

  const handleAction = async (alertId, action) => {
    try {
      await monitoringApi.alertAction(alertId, action);
      toast.success(`Alert ${action}d`);
      fetchAlerts();
    } catch (err) {
      toast.error(err.response?.data?.detail || `Failed to ${action} alert`);
    }
  };

  // Group and sort alerts
  const sortedAlerts = useMemo(() => {
    return [...alerts].sort((a, b) => {
      // Sort by severity first, then by timestamp
      const sevDiff =
        (SEVERITY_ORDER[a.severity] ?? 99) - (SEVERITY_ORDER[b.severity] ?? 99);
      if (sevDiff !== 0) return sevDiff;
      return new Date(b.created_at) - new Date(a.created_at);
    });
  }, [alerts]);

  // Count by severity
  const counts = useMemo(() => {
    const c = { critical: 0, warning: 0, info: 0, total: alerts.length };
    alerts.forEach((a) => {
      if (c[a.severity] !== undefined) c[a.severity]++;
    });
    return c;
  }, [alerts]);

  if (isLoading) return <LoadingSpinner className="py-12" />;

  return (
    <div className="space-y-4">
      {/* Summary bar */}
      <div className="flex items-center gap-4 bg-white rounded-xl shadow-sm border border-gray-200 p-4">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-gray-700">Alerts</span>
          <span className="text-sm text-gray-500">({counts.total})</span>
        </div>
        <div className="flex items-center gap-3 ml-auto">
          {counts.critical > 0 && (
            <Badge variant="red">{counts.critical} critical</Badge>
          )}
          {counts.warning > 0 && (
            <Badge variant="yellow">{counts.warning} warning</Badge>
          )}
          {counts.info > 0 && (
            <Badge variant="blue">{counts.info} info</Badge>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-0.5">
          {["all", "active", "acknowledged", "resolved"].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 text-xs rounded-md capitalize transition-colors ${
                filter === f
                  ? "bg-white text-gray-900 shadow-sm font-medium"
                  : "text-gray-500 hover:text-gray-700"
              }`}
            >
              {f}
            </button>
          ))}
        </div>
        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="rounded-lg border border-gray-300 px-2 py-1.5 text-xs"
        >
          <option value="all">All Severities</option>
          <option value="critical">Critical</option>
          <option value="warning">Warning</option>
          <option value="info">Info</option>
        </select>
      </div>

      {/* Alert cards */}
      <div className="space-y-3">
        {sortedAlerts.map((alert) => (
          <div
            key={alert.id}
            className={`bg-white rounded-xl shadow-sm border p-5 ${
              alert.severity === "critical"
                ? "border-red-200 border-l-4 border-l-red-500"
                : alert.severity === "warning"
                ? "border-yellow-200 border-l-4 border-l-yellow-500"
                : "border-gray-200 border-l-4 border-l-blue-400"
            }`}
          >
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <div className="flex items-center gap-2 mb-1">
                  <Badge variant={SEVERITY_COLORS[alert.severity]}>
                    {alert.severity}
                  </Badge>
                  <Badge variant={alert.status === "active" ? "red" : "gray"}>
                    {alert.status}
                  </Badge>
                  <span className="text-xs text-gray-400">
                    {alert.alert_type || alert.rule_name}
                  </span>
                </div>
                <p className="text-sm font-medium text-gray-900">{alert.message}</p>
                {alert.details && (
                  <p className="text-xs text-gray-500 mt-1">{alert.details}</p>
                )}
                <div className="flex items-center gap-4 mt-2">
                  {alert.deployment_name && (
                    <span className="text-xs text-gray-500">
                      Deployment: {alert.deployment_name}
                    </span>
                  )}
                  {alert.metric_name && (
                    <span className="text-xs text-gray-500">
                      Metric: {alert.metric_name}
                    </span>
                  )}
                  {alert.metric_value != null && (
                    <span className="text-xs text-gray-500">
                      Value: {Number(alert.metric_value).toFixed(4)}
                    </span>
                  )}
                  <span className="text-xs text-gray-400">
                    {new Date(alert.created_at).toLocaleString()}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-2 ml-4">
                {alert.status === "active" && (
                  <Button
                    variant="secondary"
                    size="xs"
                    onClick={() => handleAction(alert.id, "acknowledge")}
                  >
                    Acknowledge
                  </Button>
                )}
                {alert.status !== "resolved" && (
                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={() => handleAction(alert.id, "resolve")}
                  >
                    Resolve
                  </Button>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      {sortedAlerts.length === 0 && (
        <div className="text-center py-12 text-sm text-gray-500">
          No alerts match the current filters
        </div>
      )}
    </div>
  );
}
