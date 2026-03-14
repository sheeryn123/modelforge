import React, { useState, useEffect } from "react";
import { inferenceApi } from "../../api/inference";
import useDeploymentStore from "../../stores/deploymentStore";
import Button from "../Common/Button";
import toast from "react-hot-toast";

export default function InferencePlayground() {
  const { deployments, fetchDeployments } = useDeploymentStore();
  const [selectedDeployment, setSelectedDeployment] = useState("");
  const [inputMode, setInputMode] = useState("json");
  const [inputData, setInputData] = useState('{\n  "features": [1.0, 2.0, 3.0]\n}');
  const [csvInput, setCsvInput] = useState("feature_1,feature_2,feature_3\n1.0,2.0,3.0");
  const [response, setResponse] = useState(null);
  const [error, setError] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [latency, setLatency] = useState(null);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    fetchDeployments({ status: "active" });
  }, [fetchDeployments]);

  const activeDeployments = deployments.filter((d) => d.status === "active");

  const parseInput = () => {
    if (inputMode === "json") {
      try {
        return JSON.parse(inputData);
      } catch (err) {
        throw new Error(`Invalid JSON: ${err.message}`);
      }
    }
    // Parse CSV to array of objects
    const lines = csvInput.trim().split("\n");
    if (lines.length < 2) throw new Error("CSV must have a header row and at least one data row");
    const headers = lines[0].split(",").map((h) => h.trim());
    const rows = lines.slice(1).map((line) => {
      const values = line.split(",").map((v) => {
        const trimmed = v.trim();
        const num = Number(trimmed);
        return isNaN(num) ? trimmed : num;
      });
      const row = {};
      headers.forEach((h, i) => {
        row[h] = values[i];
      });
      return row;
    });
    return rows.length === 1 ? rows[0] : rows;
  };

  const handlePredict = async () => {
    if (!selectedDeployment) {
      toast.error("Select a deployment first");
      return;
    }

    let parsed;
    try {
      parsed = parseInput();
    } catch (err) {
      setError(err.message);
      return;
    }

    setIsLoading(true);
    setError(null);
    setResponse(null);
    const startTime = performance.now();

    try {
      const dep = activeDeployments.find((d) => d.id === selectedDeployment);
      const deploymentName = dep?.name || selectedDeployment;
      const result = await inferenceApi.predict(deploymentName, parsed);
      const elapsed = Math.round(performance.now() - startTime);
      setLatency(elapsed);
      setResponse(result.data);

      // Add to history
      setHistory((prev) => [
        {
          timestamp: new Date().toISOString(),
          deployment: deploymentName,
          input: parsed,
          output: result.data,
          latency: elapsed,
        },
        ...prev.slice(0, 19), // keep last 20
      ]);
    } catch (err) {
      const elapsed = Math.round(performance.now() - startTime);
      setLatency(elapsed);
      setError(
        err.response?.data?.detail ||
          err.response?.data?.message ||
          err.message ||
          "Prediction failed"
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleClearHistory = () => {
    setHistory([]);
  };

  const formatJson = (obj) => {
    try {
      return JSON.stringify(obj, null, 2);
    } catch {
      return String(obj);
    }
  };

  return (
    <div className="space-y-6">
      {/* Controls */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Inference Playground</h3>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Left: Input */}
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Deployment
              </label>
              <select
                value={selectedDeployment}
                onChange={(e) => setSelectedDeployment(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              >
                <option value="">Select active deployment</option>
                {activeDeployments.map((dep) => (
                  <option key={dep.id} value={dep.id}>
                    {dep.name} ({dep.model_name || "model"} v{dep.model_version || "?"})
                  </option>
                ))}
              </select>
              {activeDeployments.length === 0 && (
                <p className="text-xs text-amber-600 mt-1">
                  No active deployments. Deploy and activate a model first.
                </p>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setInputMode("json")}
                className={`px-3 py-1.5 text-xs rounded-lg ${
                  inputMode === "json"
                    ? "bg-brand-100 text-brand-700"
                    : "bg-gray-100 text-gray-600"
                }`}
              >
                JSON
              </button>
              <button
                onClick={() => setInputMode("csv")}
                className={`px-3 py-1.5 text-xs rounded-lg ${
                  inputMode === "csv"
                    ? "bg-brand-100 text-brand-700"
                    : "bg-gray-100 text-gray-600"
                }`}
              >
                CSV
              </button>
            </div>

            {inputMode === "json" ? (
              <textarea
                value={inputData}
                onChange={(e) => setInputData(e.target.value)}
                className="w-full h-48 rounded-lg border border-gray-300 px-4 py-3 text-sm font-mono bg-gray-50 focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder='{"features": [...]}'
                spellCheck={false}
              />
            ) : (
              <textarea
                value={csvInput}
                onChange={(e) => setCsvInput(e.target.value)}
                className="w-full h-48 rounded-lg border border-gray-300 px-4 py-3 text-sm font-mono bg-gray-50 focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="feature_1,feature_2,feature_3&#10;1.0,2.0,3.0"
                spellCheck={false}
              />
            )}

            <Button
              variant="primary"
              fullWidth
              onClick={handlePredict}
              loading={isLoading}
              disabled={!selectedDeployment}
            >
              {isLoading ? "Running..." : "Send Prediction"}
            </Button>
          </div>

          {/* Right: Output */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <label className="block text-sm font-medium text-gray-700">Response</label>
              {latency != null && (
                <span className="text-xs text-gray-500">
                  Latency: {latency}ms
                </span>
              )}
            </div>

            {error && (
              <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
                <p className="text-sm text-red-700 font-medium">Error</p>
                <p className="text-sm text-red-600 mt-1 font-mono">{error}</p>
              </div>
            )}

            {response && (
              <pre className="h-48 overflow-auto rounded-lg border border-gray-300 bg-gray-900 text-green-400 px-4 py-3 text-sm font-mono">
                {formatJson(response)}
              </pre>
            )}

            {!response && !error && (
              <div className="h-48 flex items-center justify-center rounded-lg border border-dashed border-gray-300 bg-gray-50 text-sm text-gray-400">
                Response will appear here
              </div>
            )}
          </div>
        </div>
      </div>

      {/* History */}
      {history.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-medium text-gray-900">
              Request History ({history.length})
            </h3>
            <button
              onClick={handleClearHistory}
              className="text-xs text-gray-500 hover:text-red-600"
            >
              Clear
            </button>
          </div>
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {history.map((entry, idx) => (
              <div
                key={idx}
                className="border border-gray-100 rounded-lg p-3 hover:bg-gray-50"
              >
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-gray-700">
                      {entry.deployment}
                    </span>
                    <span className="text-xs text-gray-400">
                      {new Date(entry.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <span className="text-xs text-gray-500">{entry.latency}ms</span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <pre className="text-xs font-mono text-gray-600 bg-gray-50 rounded p-2 overflow-hidden max-h-16">
                    {formatJson(entry.input)}
                  </pre>
                  <pre className="text-xs font-mono text-green-700 bg-green-50 rounded p-2 overflow-hidden max-h-16">
                    {formatJson(entry.output)}
                  </pre>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
