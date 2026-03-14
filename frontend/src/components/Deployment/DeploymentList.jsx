import React, { useEffect, useState } from "react";
import useDeploymentStore from "../../stores/deploymentStore";
import Badge from "../Common/Badge";
import LoadingSpinner from "../Common/LoadingSpinner";
import EmptyState from "../Common/EmptyState";
import Button from "../Common/Button";
import Modal from "../Common/Modal";
import DeployConfig from "./DeployConfig";
import toast from "react-hot-toast";

export default function DeploymentList() {
  const {
    deployments,
    total,
    isLoading,
    fetchDeployments,
    activateDeployment,
    deleteDeployment,
  } = useDeploymentStore();

  const [showCreate, setShowCreate] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  useEffect(() => {
    fetchDeployments();
  }, [fetchDeployments]);

  const handleActivate = async (id) => {
    try {
      await activateDeployment(id);
      toast.success("Deployment activated");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Activation failed");
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Are you sure you want to delete this deployment?")) return;
    setDeletingId(id);
    try {
      await deleteDeployment(id);
      toast.success("Deployment deleted");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Delete failed");
    } finally {
      setDeletingId(null);
    }
  };

  const getStatusColor = (status) => {
    const map = {
      active: "green",
      pending: "yellow",
      stopped: "gray",
      failed: "red",
      deploying: "blue",
    };
    return map[status] || "gray";
  };

  if (isLoading) return <LoadingSpinner className="py-12" />;

  if (deployments.length === 0) {
    return (
      <>
        <EmptyState
          title="No deployments"
          message="Deploy a model version to start serving predictions."
          action={
            <Button variant="primary" onClick={() => setShowCreate(true)}>
              Create Deployment
            </Button>
          }
        />
        <Modal
          isOpen={showCreate}
          onClose={() => setShowCreate(false)}
          title="Create Deployment"
          size="lg"
        >
          <DeployConfig
            onSuccess={() => {
              setShowCreate(false);
              fetchDeployments();
            }}
          />
        </Modal>
      </>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <p className="text-sm text-gray-500">
          {total} deployment{total !== 1 ? "s" : ""}
        </p>
        <Button variant="primary" onClick={() => setShowCreate(true)}>
          Create Deployment
        </Button>
      </div>

      <div className="grid gap-4">
        {deployments.map((dep) => (
          <div
            key={dep.id}
            className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 hover:shadow-md transition-shadow"
          >
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <div className="flex items-center gap-3">
                  <h3 className="text-base font-semibold text-gray-900">{dep.name}</h3>
                  <Badge variant={getStatusColor(dep.status)}>{dep.status}</Badge>
                </div>
                {dep.description && (
                  <p className="text-sm text-gray-500 mt-1">{dep.description}</p>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-4">
                  <div>
                    <p className="text-xs text-gray-500">Model</p>
                    <p className="text-sm font-medium">{dep.model_name || dep.model_id}</p>
                  </div>
                  <div>
                    <p className="text-xs text-gray-500">Version</p>
                    <p className="text-sm font-mono">{dep.model_version || "-"}</p>
                  </div>
                  <div>
                    <p className="text-xs text-gray-500">Endpoint</p>
                    <p className="text-sm font-mono text-brand-600 truncate">
                      {dep.endpoint || `/inference/${dep.name}/predict`}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-gray-500">Created</p>
                    <p className="text-sm">
                      {new Date(dep.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>

                {dep.resource_config && (
                  <div className="flex gap-4 mt-3 pt-3 border-t border-gray-100">
                    {dep.resource_config.cpu && (
                      <span className="text-xs text-gray-500">
                        CPU: {dep.resource_config.cpu}
                      </span>
                    )}
                    {dep.resource_config.memory_mb && (
                      <span className="text-xs text-gray-500">
                        Memory: {dep.resource_config.memory_mb}MB
                      </span>
                    )}
                    {dep.resource_config.replicas && (
                      <span className="text-xs text-gray-500">
                        Replicas: {dep.resource_config.replicas}
                      </span>
                    )}
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2 ml-4">
                {dep.status !== "active" && (
                  <Button
                    variant="success"
                    size="sm"
                    onClick={() => handleActivate(dep.id)}
                  >
                    Activate
                  </Button>
                )}
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => handleDelete(dep.id)}
                  loading={deletingId === dep.id}
                >
                  Delete
                </Button>
              </div>
            </div>
          </div>
        ))}
      </div>

      <Modal
        isOpen={showCreate}
        onClose={() => setShowCreate(false)}
        title="Create Deployment"
        size="lg"
      >
        <DeployConfig
          onSuccess={() => {
            setShowCreate(false);
            fetchDeployments();
          }}
        />
      </Modal>
    </div>
  );
}
