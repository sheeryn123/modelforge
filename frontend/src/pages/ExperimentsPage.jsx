import React, { useState } from "react";
import { Routes, Route, useParams, useNavigate } from "react-router-dom";
import ExperimentList from "../components/Experiments/ExperimentList";
import RunComparison from "../components/Experiments/RunComparison";
import ParamTable from "../components/Experiments/ParamTable";
import useExperimentStore from "../stores/experimentStore";
import Button from "../components/Common/Button";
import Modal from "../components/Common/Modal";
import ErrorBoundary from "../components/Common/ErrorBoundary";
import toast from "react-hot-toast";

function CreateExperimentForm({ onSuccess }) {
  const { createExperiment } = useExperimentStore();
  const [form, setForm] = useState({
    name: "",
    description: "",
    tags: "",
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      toast.error("Experiment name is required");
      return;
    }
    setIsSubmitting(true);
    try {
      const exp = await createExperiment({
        name: form.name,
        description: form.description,
        tags: form.tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
      toast.success("Experiment created");
      onSuccess(exp);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create experiment");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
        <input
          type="text"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          placeholder="my-experiment"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
        <textarea
          value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          rows={3}
          placeholder="Experiment description..."
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Tags</label>
        <input
          type="text"
          value={form.tags}
          onChange={(e) => setForm({ ...form, tags: e.target.value })}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          placeholder="tag1, tag2"
        />
      </div>
      <Button type="submit" variant="primary" fullWidth loading={isSubmitting}>
        Create Experiment
      </Button>
    </form>
  );
}

function ExperimentDetail() {
  const { experimentId } = useParams();
  const { currentExperiment, runs, fetchExperiment } = useExperimentStore();
  const [activeTab, setActiveTab] = useState("runs");

  React.useEffect(() => {
    if (experimentId) fetchExperiment(experimentId);
  }, [experimentId, fetchExperiment]);

  const tabs = [
    { id: "runs", label: "Run Comparison" },
    { id: "params", label: "Parameters" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          {currentExperiment?.name || "Experiment"}
        </h1>
        {currentExperiment?.description && (
          <p className="text-sm text-gray-500 mt-1">
            {currentExperiment.description}
          </p>
        )}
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

      {activeTab === "runs" && <RunComparison experimentId={experimentId} />}
      {activeTab === "params" && <ParamTable runs={runs} />}
    </div>
  );
}

function ExperimentsIndex() {
  const [showCreate, setShowCreate] = useState(false);
  const navigate = useNavigate();

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Experiments</h1>
          <p className="text-sm text-gray-500 mt-1">
            Track and compare experiment runs
          </p>
        </div>
        <Button variant="primary" onClick={() => setShowCreate(true)}>
          New Experiment
        </Button>
      </div>

      <ExperimentList />

      <Modal
        isOpen={showCreate}
        onClose={() => setShowCreate(false)}
        title="Create Experiment"
        size="md"
      >
        <CreateExperimentForm
          onSuccess={(exp) => {
            setShowCreate(false);
            navigate(`/experiments/${exp.id}`);
          }}
        />
      </Modal>
    </div>
  );
}

export default function ExperimentsPage() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route index element={<ExperimentsIndex />} />
        <Route path=":experimentId" element={<ExperimentDetail />} />
      </Routes>
    </ErrorBoundary>
  );
}
