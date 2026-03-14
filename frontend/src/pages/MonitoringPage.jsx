import React, { useEffect, useState } from "react";
import useDeploymentStore from "../stores/deploymentStore";
import { monitoringApi } from "../api/monitoring";
import DriftChart from "../components/Monitoring/DriftChart";
import PerformanceTimeline from "../components/Monitoring/PerformanceTimeline";
import AlertList from "../components/Monitoring/AlertList";
import FeatureDrift from "../components/Monitoring/FeatureDrift";
import LoadingSpinner from "../components/Common/LoadingSpinner";
import ErrorBoundary from "../components/Common/ErrorBoundary";

export default function MonitoringPage() {
  const { deployments, fetchDeployments } = useDeploymentStore();
  const [selectedDeployment, setSelectedDeployment] = useState("");
  const [activeTab, setActiveTab] = useState("performance");
  const [performanceData, setPerformanceData] = useState([]);
  const [driftData, setDriftData] = useState([]);
  const [featureDriftData, setFeatureDriftData] = useState([]);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    fetchDeployments();
  }, [fetchDeployments]);

  // Auto-select first active deployment
  useEffect(() => {
    if (!selectedDeployment && deployments.length > 0) {
      const active = deployments.find((d) => d.status === "active");
      setSelectedDeployment(active?.id || deployments[0].id);
    }
  }, [deployments, selectedDeployment]);

  // Fetch monitoring data when deployment changes
  useEffect(() => {
    if (!selectedDeployment) return;

    const fetchData = async () => {
      setIsLoading(true);
      try {
        const [perfRes, timelineRes] = await Promise.allSettled([
          monitoringApi.getPerformance(selectedDeployment),
          monitoringApi.getTimeline(selectedDeployment, 24),
        ]);

        if (perfRes.status === "fulfilled") {
          const perf = perfRes.value.data;
          setDriftData(perf.drift_history || []);
          setFeatureDriftData(perf.feature_drifts || []);
        }

        if (timelineRes.status === "fulfilled") {
          setPerformanceData(timelineRes.value.data.windows || timelineRes.value.data || []);
        }
      } catch (err) {
        console.error("Failed to fetch monitoring data:", err);
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, [selectedDeployment]);

  const tabs = [
    { id: "performance", label: "Performance" },
    { id: "drift", label: "Data Drift" },
    { id: "features", label: "Feature Drift" },
    { id: "alerts", label: "Alerts" },
  ];

  return (
    <ErrorBoundary>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Monitoring</h1>
            <p className="text-sm text-gray-500 mt-1">
              Track model performance, data drift, and alerts
            </p>
          </div>
          <select
            value={selectedDeployment}
            onChange={(e) => setSelectedDeployment(e.target.value)}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
          >
            <option value="">Select deployment</option>
            {deployments.map((dep) => (
              <option key={dep.id} value={dep.id}>
                {dep.name} ({dep.status})
              </option>
            ))}
          </select>
        </div>

        {/* Tab navigation */}
        <div className="flex items-center gap-1 border-b border-gray-200">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.id
                  ? "border-brand-600 text-brand-600"
                  : "border-transparent text-gray-500 hover:text-gray-700"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {!selectedDeployment ? (
          <div className="text-center py-12 text-gray-500">
            Select a deployment to view monitoring data
          </div>
        ) : isLoading ? (
          <LoadingSpinner className="py-12" />
        ) : (
          <>
            {activeTab === "performance" && (
              <PerformanceTimeline
                data={performanceData}
                title="Model Performance"
                metrics={["accuracy", "latency_ms", "throughput", "error_rate"]}
              />
            )}

            {activeTab === "drift" && (
              <DriftChart
                data={driftData}
                title="Overall Data Drift"
                threshold={0.1}
              />
            )}

            {activeTab === "features" && (
              <FeatureDrift
                features={featureDriftData}
                title="Feature-Level Drift Analysis"
                threshold={0.1}
              />
            )}

            {activeTab === "alerts" && (
              <AlertList deploymentId={selectedDeployment} />
            )}
          </>
        )}
      </div>
    </ErrorBoundary>
  );
}
