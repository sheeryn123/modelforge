import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "react-hot-toast";
import Layout from "./components/Layout/Layout";
import ProtectedRoute from "./components/Auth/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import DashboardPage from "./pages/DashboardPage";
import ModelsPage from "./pages/ModelsPage";
import ExperimentsPage from "./pages/ExperimentsPage";
import DeploymentsPage from "./pages/DeploymentsPage";
import MonitoringPage from "./pages/MonitoringPage";
import InferencePage from "./pages/InferencePage";
import SettingsPage from "./pages/SettingsPage";

export default function App() {
  return (
    <>
      <Toaster position="top-right" />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="models/*" element={<ModelsPage />} />
          <Route path="experiments/*" element={<ExperimentsPage />} />
          <Route path="deployments/*" element={<DeploymentsPage />} />
          <Route path="monitoring" element={<MonitoringPage />} />
          <Route path="inference" element={<InferencePage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
