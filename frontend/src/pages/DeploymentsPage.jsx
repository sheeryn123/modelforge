import React from "react";
import DeploymentList from "../components/Deployment/DeploymentList";
import ErrorBoundary from "../components/Common/ErrorBoundary";

export default function DeploymentsPage() {
  return (
    <ErrorBoundary>
      <div>
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">Deployments</h1>
          <p className="text-sm text-gray-500 mt-1">
            Manage model deployments and serving endpoints
          </p>
        </div>
        <DeploymentList />
      </div>
    </ErrorBoundary>
  );
}
