import React, { useState, useMemo } from "react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

const METRIC_COLORS = {
  accuracy: "#16a34a",
  precision: "#2563eb",
  recall: "#ca8a04",
  f1_score: "#9333ea",
  latency_ms: "#dc2626",
  throughput: "#0891b2",
  error_rate: "#e11d48",
};

const TIME_RANGES = [
  { label: "1h", hours: 1 },
  { label: "6h", hours: 6 },
  { label: "24h", hours: 24 },
  { label: "7d", hours: 168 },
  { label: "30d", hours: 720 },
];

export default function PerformanceTimeline({
  data = [],
  title = "Performance Timeline",
  metrics = ["accuracy", "latency_ms"],
  height = 320,
}) {
  const [selectedMetrics, setSelectedMetrics] = useState(metrics);
  const [timeRange, setTimeRange] = useState("24h");

  // Available metrics from the data
  const availableMetrics = useMemo(() => {
    const metricSet = new Set();
    data.forEach((point) => {
      Object.keys(point).forEach((key) => {
        if (key !== "timestamp" && key !== "window" && key !== "step") {
          metricSet.add(key);
        }
      });
    });
    return Array.from(metricSet);
  }, [data]);

  // Filter data by time range
  const filteredData = useMemo(() => {
    const rangeConfig = TIME_RANGES.find((r) => r.label === timeRange);
    if (!rangeConfig || data.length === 0) return data;

    const cutoff = new Date();
    cutoff.setHours(cutoff.getHours() - rangeConfig.hours);

    return data
      .filter((point) => {
        if (!point.timestamp) return true;
        return new Date(point.timestamp) >= cutoff;
      })
      .map((point) => ({
        ...point,
        time: point.timestamp
          ? new Date(point.timestamp).toLocaleString("en-US", {
              month: "short",
              day: "numeric",
              hour: "2-digit",
              minute: "2-digit",
            })
          : point.window || point.step,
      }));
  }, [data, timeRange]);

  const toggleMetric = (metric) => {
    setSelectedMetrics((prev) =>
      prev.includes(metric)
        ? prev.filter((m) => m !== metric)
        : [...prev, metric]
    );
  };

  // Summary statistics
  const summaryStats = useMemo(() => {
    const stats = {};
    selectedMetrics.forEach((metric) => {
      const values = filteredData
        .map((d) => d[metric])
        .filter((v) => v != null && !isNaN(v));
      if (values.length > 0) {
        stats[metric] = {
          current: values[values.length - 1],
          avg: values.reduce((a, b) => a + b, 0) / values.length,
          min: Math.min(...values),
          max: Math.max(...values),
        };
      }
    });
    return stats;
  }, [filteredData, selectedMetrics]);

  const formatValue = (value, metric) => {
    if (value == null) return "-";
    if (metric === "latency_ms") return `${value.toFixed(1)}ms`;
    if (metric === "throughput") return `${value.toFixed(0)} req/s`;
    if (metric === "error_rate") return `${(value * 100).toFixed(2)}%`;
    return value.toFixed(4);
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <h4 className="text-sm font-semibold text-gray-900">{title}</h4>
        <div className="flex items-center gap-2">
          {TIME_RANGES.map((range) => (
            <button
              key={range.label}
              onClick={() => setTimeRange(range.label)}
              className={`px-2 py-1 text-xs rounded-md transition-colors ${
                timeRange === range.label
                  ? "bg-brand-100 text-brand-700 font-medium"
                  : "text-gray-500 hover:bg-gray-100"
              }`}
            >
              {range.label}
            </button>
          ))}
        </div>
      </div>

      {/* Metric toggles */}
      <div className="flex flex-wrap gap-2 mb-4">
        {availableMetrics.map((metric) => {
          const isActive = selectedMetrics.includes(metric);
          const color = METRIC_COLORS[metric] || "#6b7280";
          return (
            <button
              key={metric}
              onClick={() => toggleMetric(metric)}
              className={`px-2.5 py-1 text-xs rounded-full border transition-colors ${
                isActive
                  ? "border-transparent text-white"
                  : "border-gray-200 text-gray-500 bg-white hover:bg-gray-50"
              }`}
              style={isActive ? { backgroundColor: color } : {}}
            >
              {metric.replace(/_/g, " ")}
            </button>
          );
        })}
      </div>

      {/* Summary stats */}
      {Object.keys(summaryStats).length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
          {selectedMetrics.map((metric) => {
            const stat = summaryStats[metric];
            if (!stat) return null;
            return (
              <div key={metric} className="text-center p-2 bg-gray-50 rounded-lg">
                <p className="text-xs text-gray-500 truncate">
                  {metric.replace(/_/g, " ")}
                </p>
                <p className="text-lg font-bold font-mono text-gray-900">
                  {formatValue(stat.current, metric)}
                </p>
                <p className="text-xs text-gray-400">
                  avg: {formatValue(stat.avg, metric)}
                </p>
              </div>
            );
          })}
        </div>
      )}

      {/* Chart */}
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart
          data={filteredData}
          margin={{ top: 5, right: 10, left: 0, bottom: 5 }}
        >
          <defs>
            {selectedMetrics.map((metric) => {
              const color = METRIC_COLORS[metric] || "#6b7280";
              return (
                <linearGradient
                  key={metric}
                  id={`gradient-${metric}`}
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop offset="5%" stopColor={color} stopOpacity={0.15} />
                  <stop offset="95%" stopColor={color} stopOpacity={0} />
                </linearGradient>
              );
            })}
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis dataKey="time" tick={{ fontSize: 10 }} interval="preserveStartEnd" />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip
            contentStyle={{
              borderRadius: 8,
              border: "1px solid #e5e7eb",
              fontSize: 12,
            }}
            formatter={(value, name) => [formatValue(value, name), name]}
          />
          <Legend />
          {selectedMetrics.map((metric) => {
            const color = METRIC_COLORS[metric] || "#6b7280";
            return (
              <Area
                key={metric}
                type="monotone"
                dataKey={metric}
                stroke={color}
                strokeWidth={2}
                fill={`url(#gradient-${metric})`}
                dot={false}
                activeDot={{ r: 4, fill: color }}
                name={metric.replace(/_/g, " ")}
              />
            );
          })}
        </AreaChart>
      </ResponsiveContainer>

      {filteredData.length === 0 && (
        <div className="text-center py-8 text-sm text-gray-400">
          No performance data available for the selected time range
        </div>
      )}
    </div>
  );
}
