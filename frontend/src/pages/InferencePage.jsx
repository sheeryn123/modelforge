import React from "react";
import InferencePlayground from "../components/Deployment/InferencePlayground";
import ErrorBoundary from "../components/Common/ErrorBoundary";

export default function InferencePage() {
  return (
    <ErrorBoundary>
      <div>
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">Inference</h1>
          <p className="text-sm text-gray-500 mt-1">
            Test model predictions with the inference playground
          </p>
        </div>
        <InferencePlayground />
      </div>
    </ErrorBoundary>
  );
}
