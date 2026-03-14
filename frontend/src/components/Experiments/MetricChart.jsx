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
  BarChart,
  Bar,
} from "recharts";

const CHART_COLORS = [
  "#2563eb",
  "#dc2626",
  "#16a34a",
  "#ca8a04",
  "#9333ea",
  "#0891b2",
  "#e11d48",
  "#65a30d",
];

export default function MetricChart({
  title,
  runs = [],
  metricKey,
  metricHistory,
  chartType = "auto",
  height = 280,
}) {
  const [activeChart, setActiveChart] = useState(
    chartType === "auto" ? "bar" : chartType
  );

  // Bar chart data: one bar per run for a single metric value
  const barData = useMemo(() => {
    return runs
      .filter((run) => run.metrics?.[metricKey] != null)
      .map((run, idx) => ({
        name: run.run_name || `Run ${(run.run_id || "").slice(0, 8)}`,
        value: Number(run.metrics[metricKey]),
        fill: CHART_COLORS[idx % CHART_COLORS.length],
      }));
  }, [runs, metricKey]);

  // Line chart data: if metric history is provided (step-by-step values)
  const lineData = useMemo(() => {
    if (metricHistory && Array.isArray(metricHistory)) {
      return metricHistory.map((point) => ({
        step: point.step,
        value: point.value,
      }));
    }
    // If no history, create single-point line from run metrics
    return runs
      .filter((run) => run.metrics?.[metricKey] != null)
      .map((run, idx) => ({
        step: idx + 1,
        value: Number(run.metrics[metricKey]),
        name: run.run_name || `Run ${(run.run_id || "").slice(0, 8)}`,
      }));
  }, [runs, metricKey, metricHistory]);

  // Compute summary stats
  const stats = useMemo(() => {
    const values = barData.map((d) => d.value);
    if (values.length === 0) return null;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const avg = values.reduce((a, b) => a + b, 0) / values.length;
    return { min, max, avg, count: values.length };
  }, [barData]);

  const formatValue = (v) => {
    if (v == null) return "-";
    if (Math.abs(v) >= 1000) return v.toFixed(1);
    if (Math.abs(v) >= 1) return v.toFixed(3);
    return v.toFixed(5);
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <h4 className="text-sm font-semibold text-gray-900">{title}</h4>
        <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-0.5">
          <button
            onClick={() => setActiveChart("bar")}
            className={`px-2 py-1 text-xs rounded-md transition-colors ${
              activeChart === "bar"
                ? "bg-white text-gray-900 shadow-sm"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Bar
          </button>
          <button
            onClick={() => setActiveChart("line")}
            className={`px-2 py-1 text-xs rounded-md transition-colors ${
              activeChart === "line"
                ? "bg-white text-gray-900 shadow-sm"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Line
          </button>
        </div>
      </div>

      {/* Stats summary */}
      {stats && (
        <div className="grid grid-cols-3 gap-2 mb-4">
          <div className="text-center">
            <p className="text-xs text-gray-500">Min</p>
            <p className="text-sm font-mono font-medium text-gray-900">
              {formatValue(stats.min)}
            </p>
          </div>
          <div className="text-center">
            <p className="text-xs text-gray-500">Mean</p>
            <p className="text-sm font-mono font-medium text-gray-900">
              {formatValue(stats.avg)}
            </p>
          </div>
          <div className="text-center">
            <p className="text-xs text-gray-500">Max</p>
            <p className="text-sm font-mono font-medium text-gray-900">
              {formatValue(stats.max)}
            </p>
          </div>
        </div>
      )}

      {/* Chart */}
      <ResponsiveContainer width="100%" height={height}>
        {activeChart === "bar" ? (
          <BarChart data={barData} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis
              dataKey="name"
              tick={{ fontSize: 11 }}
              interval={0}
              angle={-20}
              textAnchor="end"
              height={50}
            />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip
              formatter={(value) => [formatValue(value), metricKey]}
              contentStyle={{
                borderRadius: 8,
                border: "1px solid #e5e7eb",
                fontSize: 12,
              }}
            />
            <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={48} />
          </BarChart>
        ) : (
          <LineChart data={lineData} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis dataKey="step" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip
              formatter={(value) => [formatValue(value), metricKey]}
              contentStyle={{
                borderRadius: 8,
                border: "1px solid #e5e7eb",
                fontSize: 12,
              }}
            />
            <Legend />
            <Line
              type="monotone"
              dataKey="value"
              stroke="#2563eb"
              strokeWidth={2}
              dot={{ r: 3 }}
              activeDot={{ r: 5 }}
            />
          </LineChart>
        )}
      </ResponsiveContainer>

      {barData.length === 0 && (
        <div className="text-center py-4 text-sm text-gray-400">
          No data available for this metric
        </div>
      )}
    </div>
  );
}
