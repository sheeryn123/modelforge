import React, { useState, useEffect } from "react";
import useExperimentStore from "../../stores/experimentStore";
import Badge from "../Common/Badge";
import LoadingSpinner from "../Common/LoadingSpinner";
import MetricChart from "./MetricChart";

export default function RunComparison({ experimentId }) {
  const { runs, fetchRuns, compareRuns } = useExperimentStore();
  const [selectedRunIds, setSelectedRunIds] = useState([]);
  const [comparisonData, setComparisonData] = useState(null);
  const [metricKeys, setMetricKeys] = useState([]);
  const [isComparing, setIsComparing] = useState(false);

  useEffect(() => {
    if (experimentId) fetchRuns(experimentId);
  }, [experimentId, fetchRuns]);

  const toggleRunSelection = (runId) => {
    setSelectedRunIds((prev) =>
      prev.includes(runId) ? prev.filter((id) => id !== runId) : [...prev, runId]
    );
  };

  const handleCompare = async () => {
    if (selectedRunIds.length < 2) return;
    setIsComparing(true);
    try {
      const data = await compareRuns(selectedRunIds, metricKeys.length > 0 ? metricKeys : undefined);
      setComparisonData(data);
    } catch (err) {
      console.error("Comparison failed:", err);
    } finally {
      setIsComparing(false);
    }
  };

  const availableMetrics =
    comparisonData?.metric_keys || metricKeys.length > 0
      ? metricKeys
      : ["accuracy", "loss", "f1_score", "precision", "recall"];

  return (
    <div className="space-y-6">
      {/* Run selection */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-medium text-gray-900">Select Runs to Compare</h3>
          <div className="flex items-center gap-3">
            <span className="text-sm text-gray-500">
              {selectedRunIds.length} selected
            </span>
            <button
              onClick={handleCompare}
              disabled={selectedRunIds.length < 2 || isComparing}
              className="px-4 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isComparing ? "Comparing..." : "Compare"}
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase w-10">
                  Select
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                  Run Name
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                  Duration
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                  Started
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {runs.map((run) => (
                <tr
                  key={run.id}
                  className={`hover:bg-gray-50 cursor-pointer ${
                    selectedRunIds.includes(run.id) ? "bg-brand-50" : ""
                  }`}
                  onClick={() => toggleRunSelection(run.id)}
                >
                  <td className="px-4 py-3">
                    <input
                      type="checkbox"
                      checked={selectedRunIds.includes(run.id)}
                      onChange={() => toggleRunSelection(run.id)}
                      className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                    />
                  </td>
                  <td className="px-4 py-3 text-sm font-medium text-gray-900">
                    {run.name || `Run ${run.id.slice(0, 8)}`}
                  </td>
                  <td className="px-4 py-3">
                    <Badge stage={run.status}>{run.status}</Badge>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">
                    {run.duration_seconds
                      ? `${Math.round(run.duration_seconds)}s`
                      : "-"}
                  </td>
                  <td className="px-4 py-3 text-xs text-gray-500">
                    {new Date(run.started_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {runs.length === 0 && (
            <div className="text-center py-8 text-sm text-gray-500">
              No runs found for this experiment
            </div>
          )}
        </div>
      </div>

      {/* Comparison results */}
      {isComparing && <LoadingSpinner className="py-8" />}

      {comparisonData && !isComparing && (
        <div className="space-y-6">
          {/* Metrics comparison table */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
            <h3 className="text-lg font-medium text-gray-900 mb-4">
              Metric Comparison
            </h3>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                      Metric
                    </th>
                    {comparisonData.runs?.map((run) => (
                      <th
                        key={run.run_id}
                        className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase"
                      >
                        {run.run_name || run.run_id.slice(0, 8)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {(comparisonData.metric_keys || availableMetrics).map((metric) => (
                    <tr key={metric} className="hover:bg-gray-50">
                      <td className="px-4 py-3 text-sm font-medium text-gray-700">
                        {metric}
                      </td>
                      {comparisonData.runs?.map((run) => {
                        const value = run.metrics?.[metric];
                        const isBest =
                          comparisonData.best_values?.[metric]?.run_id === run.run_id;
                        return (
                          <td
                            key={run.run_id}
                            className={`px-4 py-3 text-sm font-mono ${
                              isBest ? "text-green-700 font-bold" : "text-gray-600"
                            }`}
                          >
                            {value != null ? Number(value).toFixed(4) : "-"}
                            {isBest && (
                              <span className="ml-1 text-xs text-green-600">best</span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Metric charts */}
          {comparisonData.runs && comparisonData.runs.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {(comparisonData.metric_keys || availableMetrics).slice(0, 4).map((metricKey) => (
                <MetricChart
                  key={metricKey}
                  title={metricKey}
                  runs={comparisonData.runs}
                  metricKey={metricKey}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
