import React, { useMemo, useState } from "react";

export default function ParamTable({ runs = [], highlightDiffs = true }) {
  const [sortKey, setSortKey] = useState(null);
  const [sortDir, setSortDir] = useState("asc");
  const [filter, setFilter] = useState("");

  // Collect all unique parameter keys across all runs
  const allParamKeys = useMemo(() => {
    const keys = new Set();
    runs.forEach((run) => {
      if (run.params) {
        Object.keys(run.params).forEach((k) => keys.add(k));
      }
    });
    return Array.from(keys).sort();
  }, [runs]);

  // Determine which params differ between runs
  const differingKeys = useMemo(() => {
    if (!highlightDiffs || runs.length < 2) return new Set();
    const diffKeys = new Set();
    allParamKeys.forEach((key) => {
      const values = runs.map((r) => r.params?.[key]);
      const uniqueValues = new Set(values.map((v) => JSON.stringify(v)));
      if (uniqueValues.size > 1) diffKeys.add(key);
    });
    return diffKeys;
  }, [runs, allParamKeys, highlightDiffs]);

  // Filter param keys
  const filteredKeys = useMemo(() => {
    if (!filter.trim()) return allParamKeys;
    const lowerFilter = filter.toLowerCase();
    return allParamKeys.filter((key) => key.toLowerCase().includes(lowerFilter));
  }, [allParamKeys, filter]);

  // Sort param keys
  const sortedKeys = useMemo(() => {
    if (!sortKey) return filteredKeys;
    return [...filteredKeys].sort((a, b) => {
      if (sortKey === "name") {
        return sortDir === "asc" ? a.localeCompare(b) : b.localeCompare(a);
      }
      if (sortKey === "diff") {
        const aDiff = differingKeys.has(a) ? 1 : 0;
        const bDiff = differingKeys.has(b) ? 1 : 0;
        return sortDir === "asc" ? bDiff - aDiff : aDiff - bDiff;
      }
      return 0;
    });
  }, [filteredKeys, sortKey, sortDir, differingKeys]);

  const handleSort = (key) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  };

  const formatValue = (value) => {
    if (value == null || value === undefined) return "-";
    if (typeof value === "boolean") return value ? "true" : "false";
    if (typeof value === "number") {
      if (Number.isInteger(value)) return value.toString();
      return value.toFixed(6).replace(/\.?0+$/, "");
    }
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
  };

  if (runs.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 text-center text-sm text-gray-500">
        No runs selected for parameter comparison
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="text-lg font-medium text-gray-900">
          Parameters
          {differingKeys.size > 0 && (
            <span className="ml-2 text-xs text-amber-600 font-normal">
              ({differingKeys.size} differing)
            </span>
          )}
        </h3>
        <div className="flex items-center gap-2">
          <input
            type="text"
            placeholder="Filter parameters..."
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          <button
            onClick={() => handleSort("diff")}
            className="px-3 py-1.5 text-xs bg-gray-100 text-gray-600 rounded-lg hover:bg-gray-200"
          >
            Show diffs first
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th
                onClick={() => handleSort("name")}
                className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase cursor-pointer hover:text-gray-700"
              >
                Parameter
                {sortKey === "name" && (
                  <span className="ml-1">{sortDir === "asc" ? "^" : "v"}</span>
                )}
              </th>
              {runs.map((run) => (
                <th
                  key={run.id || run.run_id}
                  className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase"
                >
                  {run.name || run.run_name || `Run ${(run.id || run.run_id || "").slice(0, 8)}`}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {sortedKeys.map((key) => {
              const isDiff = differingKeys.has(key);
              return (
                <tr
                  key={key}
                  className={
                    isDiff && highlightDiffs
                      ? "bg-amber-50 hover:bg-amber-100"
                      : "hover:bg-gray-50"
                  }
                >
                  <td className="px-6 py-3 text-sm font-medium text-gray-700 font-mono">
                    {key}
                    {isDiff && (
                      <span className="ml-2 inline-block w-2 h-2 rounded-full bg-amber-400" />
                    )}
                  </td>
                  {runs.map((run) => (
                    <td
                      key={run.id || run.run_id}
                      className="px-6 py-3 text-sm text-gray-600 font-mono"
                    >
                      {formatValue(run.params?.[key])}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
        {sortedKeys.length === 0 && (
          <div className="text-center py-8 text-sm text-gray-500">
            {filter ? "No parameters match filter" : "No parameters logged"}
          </div>
        )}
      </div>
    </div>
  );
}
