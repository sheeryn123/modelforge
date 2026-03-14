import React, { useEffect, useState } from "react";
import { monitoringApi } from "../api/monitoring";
import StatsCards from "../components/Dashboard/StatsCards";
import ModelOverview from "../components/Dashboard/ModelOverview";
import DeploymentStatus from "../components/Dashboard/DeploymentStatus";
import DriftSummary from "../components/Dashboard/DriftSummary";
import ErrorBoundary from "../components/Common/ErrorBoundary";
import LoadingSpinner from "../components/Common/LoadingSpinner";

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [recentModels, setRecentModels] = useState([]);
  const [deploymentStatus, setDeploymentStatus] = useState([]);
  const [alertSummary, setAlertSummary] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchDashboard = async () => {
      setIsLoading(true);
      try {
        const [statsRes, modelsRes, deployRes, alertRes] = await Promise.allSettled([
          monitoringApi.getDashboardStats(),
          monitoringApi.getRecentModels(),
          monitoringApi.getDeploymentStatus(),
          monitoringApi.getAlertSummary(),
        ]);

        if (statsRes.status === "fulfilled") setStats(statsRes.value.data);
        if (modelsRes.status === "fulfilled")
          setRecentModels(modelsRes.value.data.items || modelsRes.value.data);
        if (deployRes.status === "fulfilled")
          setDeploymentStatus(deployRes.value.data.items || deployRes.value.data);
        if (alertRes.status === "fulfilled")
          setAlertSummary(alertRes.value.data.items || alertRes.value.data);
      } catch (err) {
        console.error("Dashboard fetch failed:", err);
      } finally {
        setIsLoading(false);
      }
    };

    fetchDashboard();
    // Refresh every 60 seconds
    const interval = setInterval(fetchDashboard, 60000);
    return () => clearInterval(interval);
  }, []);

  if (isLoading && !stats) {
    return <LoadingSpinner className="py-12" size="lg" />;
  }

  return (
    <ErrorBoundary>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-sm text-gray-500 mt-1">
            Overview of your ML platform
          </p>
        </div>

        <StatsCards stats={stats} />

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ModelOverview models={recentModels} />
          <DeploymentStatus deployments={deploymentStatus} />
        </div>

        <DriftSummary driftData={alertSummary} />
      </div>
    </ErrorBoundary>
  );
}
