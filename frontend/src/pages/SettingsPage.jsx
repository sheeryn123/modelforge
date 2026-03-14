import React, { useState, useEffect } from "react";
import useAuthStore from "../stores/authStore";
import { authApi } from "../api/auth";
import Button from "../components/Common/Button";
import Badge from "../components/Common/Badge";
import Modal from "../components/Common/Modal";
import ErrorBoundary from "../components/Common/ErrorBoundary";
import toast from "react-hot-toast";

function ProfileSection() {
  const { user, fetchUser } = useAuthStore();

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
      <h3 className="text-lg font-medium text-gray-900 mb-4">Profile</h3>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs text-gray-500 mb-1">Username</label>
          <p className="text-sm font-medium text-gray-900">{user?.username || "-"}</p>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Email</label>
          <p className="text-sm font-medium text-gray-900">{user?.email || "-"}</p>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Full Name</label>
          <p className="text-sm font-medium text-gray-900">{user?.full_name || "-"}</p>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Joined</label>
          <p className="text-sm font-medium text-gray-900">
            {user?.created_at
              ? new Date(user.created_at).toLocaleDateString()
              : "-"}
          </p>
        </div>
      </div>
    </div>
  );
}

function ApiKeysSection() {
  const [keys, setKeys] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [newKeyForm, setNewKeyForm] = useState({ name: "", expires_in_days: 90 });
  const [createdKey, setCreatedKey] = useState(null);
  const [isCreating, setIsCreating] = useState(false);

  const fetchKeys = async () => {
    setIsLoading(true);
    try {
      const { data } = await authApi.listApiKeys();
      setKeys(data.items || data);
    } catch (err) {
      console.error("Failed to fetch API keys:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchKeys();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!newKeyForm.name.trim()) {
      toast.error("Key name is required");
      return;
    }
    setIsCreating(true);
    try {
      const { data } = await authApi.createApiKey({
        name: newKeyForm.name,
        expires_in_days: Number(newKeyForm.expires_in_days),
      });
      setCreatedKey(data.key || data.api_key);
      toast.success("API key created");
      fetchKeys();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create API key");
    } finally {
      setIsCreating(false);
    }
  };

  const handleRevoke = async (keyId) => {
    if (!window.confirm("Are you sure you want to revoke this API key? This action cannot be undone."))
      return;
    try {
      await authApi.revokeApiKey(keyId);
      toast.success("API key revoked");
      fetchKeys();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to revoke key");
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast.success("Copied to clipboard");
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="text-lg font-medium text-gray-900">API Keys</h3>
        <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>
          Create Key
        </Button>
      </div>

      {/* Key list */}
      <div className="divide-y divide-gray-100">
        {isLoading ? (
          <div className="p-6 text-center text-sm text-gray-500">Loading...</div>
        ) : keys.length === 0 ? (
          <div className="p-6 text-center text-sm text-gray-500">
            No API keys. Create one to authenticate programmatic access.
          </div>
        ) : (
          keys.map((key) => (
            <div key={key.id} className="px-6 py-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-900">{key.name}</p>
                <div className="flex items-center gap-3 mt-1">
                  <span className="text-xs text-gray-500 font-mono">
                    {key.prefix || "mf_"}...{key.last_four || "****"}
                  </span>
                  <span className="text-xs text-gray-400">
                    Created {new Date(key.created_at).toLocaleDateString()}
                  </span>
                  {key.expires_at && (
                    <span className="text-xs text-gray-400">
                      Expires {new Date(key.expires_at).toLocaleDateString()}
                    </span>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={key.is_active !== false ? "green" : "red"}>
                  {key.is_active !== false ? "Active" : "Revoked"}
                </Badge>
                {key.is_active !== false && (
                  <Button
                    variant="danger"
                    size="xs"
                    onClick={() => handleRevoke(key.id)}
                  >
                    Revoke
                  </Button>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Create key modal */}
      <Modal
        isOpen={showCreate}
        onClose={() => {
          setShowCreate(false);
          setCreatedKey(null);
          setNewKeyForm({ name: "", expires_in_days: 90 });
        }}
        title={createdKey ? "API Key Created" : "Create API Key"}
        size="md"
      >
        {createdKey ? (
          <div className="space-y-4">
            <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
              <p className="text-sm text-yellow-800 font-medium mb-2">
                Copy your API key now. You won't be able to see it again.
              </p>
              <div className="flex items-center gap-2">
                <code className="flex-1 bg-white border border-yellow-300 rounded px-3 py-2 text-sm font-mono break-all">
                  {createdKey}
                </code>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => copyToClipboard(createdKey)}
                >
                  Copy
                </Button>
              </div>
            </div>
            <Button
              variant="primary"
              fullWidth
              onClick={() => {
                setShowCreate(false);
                setCreatedKey(null);
                setNewKeyForm({ name: "", expires_in_days: 90 });
              }}
            >
              Done
            </Button>
          </div>
        ) : (
          <form onSubmit={handleCreate} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Key Name
              </label>
              <input
                type="text"
                value={newKeyForm.name}
                onChange={(e) =>
                  setNewKeyForm({ ...newKeyForm, name: e.target.value })
                }
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                placeholder="e.g., CI/CD Pipeline"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Expiration (days)
              </label>
              <select
                value={newKeyForm.expires_in_days}
                onChange={(e) =>
                  setNewKeyForm({
                    ...newKeyForm,
                    expires_in_days: Number(e.target.value),
                  })
                }
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              >
                <option value={30}>30 days</option>
                <option value={90}>90 days</option>
                <option value={180}>180 days</option>
                <option value={365}>1 year</option>
              </select>
            </div>
            <Button type="submit" variant="primary" fullWidth loading={isCreating}>
              Create API Key
            </Button>
          </form>
        )}
      </Modal>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <ErrorBoundary>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
          <p className="text-sm text-gray-500 mt-1">
            Manage your account and API keys
          </p>
        </div>
        <ProfileSection />
        <ApiKeysSection />
      </div>
    </ErrorBoundary>
  );
}
