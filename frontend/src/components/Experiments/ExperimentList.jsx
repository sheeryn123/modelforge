import React, { useEffect } from "react";
import { Link } from "react-router-dom";
import useExperimentStore from "../../stores/experimentStore";
import Badge from "../Common/Badge";
import LoadingSpinner from "../Common/LoadingSpinner";

export default function ExperimentList() {
  const { experiments, isLoading, fetchExperiments } = useExperimentStore();

  useEffect(() => { fetchExperiments(); }, [fetchExperiments]);

  if (isLoading) return <LoadingSpinner className="py-12" />;

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Name</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Runs</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Tags</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Updated</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200">
          {experiments.map((exp) => (
            <tr key={exp.id} className="hover:bg-gray-50">
              <td className="px-6 py-4">
                <Link to={`/experiments/${exp.id}`} className="text-sm font-medium text-brand-600 hover:text-brand-800">
                  {exp.name}
                </Link>
                {exp.description && <p className="text-xs text-gray-500 mt-0.5 truncate max-w-xs">{exp.description}</p>}
              </td>
              <td className="px-6 py-4 text-sm">{exp.run_count}</td>
              <td className="px-6 py-4"><Badge stage={exp.lifecycle_stage}>{exp.lifecycle_stage}</Badge></td>
              <td className="px-6 py-4">
                <div className="flex gap-1">{(exp.tags || []).map((t) => <Badge key={t} variant="purple">{t}</Badge>)}</div>
              </td>
              <td className="px-6 py-4 text-xs text-gray-500">{new Date(exp.updated_at).toLocaleDateString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
