import React, { useState, useMemo } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import Badge from "../Common/Badge";

const DRIFT_THRESHOLD = 0.1;

export default function DriftChart({
  data = [],
  title = "Data Drift",
  threshold = DRIFT_THRESHOLD,
  height = 300,
  features = [],
}) {
  const [selectedFeature, setSelectedFeature] = useState("overall");

  // Format data for the chart
  const chartData = useMemo(() => {
    return data.map((point) => ({
      timestamp: point.timestamp
        ? new Date(point.timestamp).toLocaleDateString("en-US", {
            month: "short",
            day: "numeric",
            hour: "2-digit",
          })
        : point.window || point.step,
      overall: point.drift_score ?? point.overall_drift ?? 0,
      ...Object.fromEntries(
        (point.feature_drifts || []).map((fd) => [fd.feature, fd.drift_score])
      ),
    }));
  }, [data]);

  // Determine drift status
  const currentDrift = useMemo(() => {
    if (chartData.length === 0) return null;
    const latest = chartData[chartData.length - 1];
    return latest[selectedFeature] ?? latest.overall ?? 0;
  }, [chartData, selectedFeature]);

  const driftStatus = useMemo(() => {
    if (currentDrift == null) return "unknown";
    if (currentDrift < threshold * 0.5) return "stable";
    if (currentDrift < threshold) return "warning";
    return "drifted";
  }, [currentDrift, threshold]);

  const statusConfig = {
    stable: { color: "green", label: "Stable" },
    warning: { color: "yellow", label: "Warning" },
    drifted: { color: "red", label: "Drift Detected" },
    unknown: { color: "gray", label: "Unknown" },
  };

  // All available features for selection
  const featureOptions = useMemo(() => {
    const featureSet = new Set(["overall"]);
    data.forEach((point) => {
      (point.feature_drifts || []).forEach((fd) => featureSet.add(fd.feature));
    });
    features.forEach((f) => featureSet.add(f));
    return Array.from(featureSet);
  }, [data, features]);

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <h4 className="text-sm font-semibold text-gray-900">{title}</h4>
          <Badge variant={statusConfig[driftStatus].color}>
            {statusConfig[driftStatus].label}
          </Badge>
        </div>
        {featureOptions.length > 1 && (
          <select
            value={selectedFeature}
            onChange={(e) => setSelectedFeature(e.target.value)}
            className="rounded-lg border border-gray-300 px-2 py-1 text-xs"
          >
            {featureOptions.map((f) => (
              <option key={f} value={f}>
                {f === "overall" ? "Overall Drift" : f}
              </option>
            ))}
          </select>
        )}
      </div>

      {/* Current drift value */}
      {currentDrift != null && (
        <div className="flex items-center gap-4 mb-4 px-2">
          <div>
            <p className="text-xs text-gray-500">Current Score</p>
            <p className="text-2xl font-bold font-mono text-gray-900">
              {currentDrift.toFixed(4)}
            </p>
          </div>
          <div>
            <p className="text-xs text-gray-500">Threshold</p>
            <p className="text-sm font-mono text-gray-600">{threshold}</p>
          </div>
          <div>
            <p className="text-xs text-gray-500">Data Points</p>
            <p className="text-sm text-gray-600">{chartData.length}</p>
          </div>
        </div>
      )}

      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={chartData} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis dataKey="timestamp" tick={{ fontSize: 10 }} interval="preserveStartEnd" />
          <YAxis tick={{ fontSize: 11 }} domain={[0, "auto"]} />
          <Tooltip
            contentStyle={{
              borderRadius: 8,
              border: "1px solid #e5e7eb",
              fontSize: 12,
            }}
            formatter={(value) => [value?.toFixed(4), selectedFeature]}
          />
          <Legend />
          <ReferenceLine
            y={threshold}
            stroke="#ef4444"
            strokeDasharray="5 5"
            label={{ value: "Threshold", position: "right", fontSize: 10 }}
          />
          <Line
            type="monotone"
            dataKey={selectedFeature}
            stroke="#2563eb"
            strokeWidth={2}
            dot={{ r: 2 }}
            activeDot={{ r: 5, fill: "#2563eb" }}
            name={selectedFeature === "overall" ? "Overall Drift" : selectedFeature}
          />
        </LineChart>
      </ResponsiveContainer>

      {chartData.length === 0 && (
        <div className="text-center py-8 text-sm text-gray-400">
          No drift data available yet
        </div>
      )}
    </div>
  );
}
