import React, { useState, useMemo } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine,
} from "recharts";
import Badge from "../Common/Badge";

const DRIFT_THRESHOLD = 0.1;

export default function FeatureDrift({
  features = [],
  threshold = DRIFT_THRESHOLD,
  title = "Feature-Level Drift",
  height = 360,
}) {
  const [sortBy, setSortBy] = useState("drift"); // drift, name, status
  const [showOnlyDrifted, setShowOnlyDrifted] = useState(false);
  const [selectedFeature, setSelectedFeature] = useState(null);

  // Process and sort features
  const processedFeatures = useMemo(() => {
    let processed = features.map((f) => ({
      name: f.feature || f.name,
      driftScore: f.drift_score ?? f.score ?? 0,
      pValue: f.p_value ?? null,
      method: f.method || "unknown",
      mean_reference: f.reference_stats?.mean ?? f.mean_reference ?? null,
      mean_current: f.current_stats?.mean ?? f.mean_current ?? null,
      std_reference: f.reference_stats?.std ?? f.std_reference ?? null,
      std_current: f.current_stats?.std ?? f.std_current ?? null,
      isDrifted: (f.drift_score ?? f.score ?? 0) >= threshold,
    }));

    if (showOnlyDrifted) {
      processed = processed.filter((f) => f.isDrifted);
    }

    switch (sortBy) {
      case "drift":
        return processed.sort((a, b) => b.driftScore - a.driftScore);
      case "name":
        return processed.sort((a, b) => a.name.localeCompare(b.name));
      case "status":
        return processed.sort((a, b) => {
          if (a.isDrifted !== b.isDrifted) return a.isDrifted ? -1 : 1;
          return b.driftScore - a.driftScore;
        });
      default:
        return processed;
    }
  }, [features, sortBy, showOnlyDrifted, threshold]);

  // Counts
  const driftedCount = useMemo(
    () => features.filter((f) => (f.drift_score ?? f.score ?? 0) >= threshold).length,
    [features, threshold]
  );

  const getBarColor = (driftScore) => {
    if (driftScore >= threshold) return "#ef4444"; // red
    if (driftScore >= threshold * 0.7) return "#f59e0b"; // amber
    return "#22c55e"; // green
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <h4 className="text-sm font-semibold text-gray-900">{title}</h4>
          <Badge variant={driftedCount > 0 ? "red" : "green"}>
            {driftedCount} / {features.length} drifted
          </Badge>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs text-gray-600">
            <input
              type="checkbox"
              checked={showOnlyDrifted}
              onChange={(e) => setShowOnlyDrifted(e.target.checked)}
              className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
            />
            Drifted only
          </label>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="rounded-lg border border-gray-300 px-2 py-1 text-xs"
          >
            <option value="drift">Sort by drift score</option>
            <option value="name">Sort by name</option>
            <option value="status">Sort by status</option>
          </select>
        </div>
      </div>

      {/* Bar chart */}
      {processedFeatures.length > 0 && (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart
            data={processedFeatures}
            layout="vertical"
            margin={{ top: 5, right: 20, left: 100, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" horizontal={false} />
            <XAxis type="number" tick={{ fontSize: 11 }} domain={[0, "auto"]} />
            <YAxis
              type="category"
              dataKey="name"
              tick={{ fontSize: 11 }}
              width={90}
            />
            <Tooltip
              formatter={(value) => [value.toFixed(4), "Drift Score"]}
              contentStyle={{
                borderRadius: 8,
                border: "1px solid #e5e7eb",
                fontSize: 12,
              }}
            />
            <ReferenceLine
              x={threshold}
              stroke="#ef4444"
              strokeDasharray="5 5"
              label={{ value: "Threshold", position: "top", fontSize: 10 }}
            />
            <Bar dataKey="driftScore" radius={[0, 4, 4, 0]} maxBarSize={24}>
              {processedFeatures.map((entry, idx) => (
                <Cell key={idx} fill={getBarColor(entry.driftScore)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}

      {/* Feature detail table */}
      {processedFeatures.length > 0 && (
        <div className="mt-4 overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-xs">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">Feature</th>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">Score</th>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">Status</th>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">Method</th>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">P-Value</th>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">Ref Mean</th>
                <th className="px-3 py-2 text-left font-medium text-gray-500 uppercase">Cur Mean</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {processedFeatures.map((f) => (
                <tr
                  key={f.name}
                  className={`hover:bg-gray-50 cursor-pointer ${
                    selectedFeature === f.name ? "bg-brand-50" : ""
                  } ${f.isDrifted ? "bg-red-50/50" : ""}`}
                  onClick={() =>
                    setSelectedFeature(selectedFeature === f.name ? null : f.name)
                  }
                >
                  <td className="px-3 py-2 font-mono font-medium text-gray-700">{f.name}</td>
                  <td className="px-3 py-2 font-mono">{f.driftScore.toFixed(4)}</td>
                  <td className="px-3 py-2">
                    <Badge variant={f.isDrifted ? "red" : "green"}>
                      {f.isDrifted ? "Drifted" : "Stable"}
                    </Badge>
                  </td>
                  <td className="px-3 py-2 text-gray-500">{f.method}</td>
                  <td className="px-3 py-2 font-mono text-gray-500">
                    {f.pValue != null ? f.pValue.toFixed(4) : "-"}
                  </td>
                  <td className="px-3 py-2 font-mono text-gray-500">
                    {f.mean_reference != null ? f.mean_reference.toFixed(3) : "-"}
                  </td>
                  <td className="px-3 py-2 font-mono text-gray-500">
                    {f.mean_current != null ? f.mean_current.toFixed(3) : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {processedFeatures.length === 0 && (
        <div className="text-center py-8 text-sm text-gray-400">
          {showOnlyDrifted
            ? "No features with drift detected"
            : "No feature drift data available"}
        </div>
      )}
    </div>
  );
}
