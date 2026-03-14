import React from "react";
import clsx from "clsx";

const iconPaths = {
  models:
    "M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4",
  experiments:
    "M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z",
  deployments:
    "M5 12h14M12 5l7 7-7 7",
  alerts:
    "M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9",
};

const colorSchemes = {
  blue: {
    bg: "bg-blue-50",
    icon: "text-blue-600",
    trend: { up: "text-green-600", down: "text-red-600" },
  },
  green: {
    bg: "bg-green-50",
    icon: "text-green-600",
    trend: { up: "text-green-600", down: "text-red-600" },
  },
  purple: {
    bg: "bg-purple-50",
    icon: "text-purple-600",
    trend: { up: "text-green-600", down: "text-red-600" },
  },
  amber: {
    bg: "bg-amber-50",
    icon: "text-amber-600",
    trend: { up: "text-red-600", down: "text-green-600" }, // For alerts, more is bad
  },
};

function StatCard({ title, value, subtitle, icon, color = "blue", trend }) {
  const scheme = colorSchemes[color] || colorSchemes.blue;
  const iconPath = iconPaths[icon] || iconPaths.models;

  const trendDirection =
    trend > 0 ? "up" : trend < 0 ? "down" : null;

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">
            {title}
          </p>
          <p className="mt-2 text-2xl font-bold text-gray-900">{value}</p>
          {subtitle && (
            <p className="mt-1 text-xs text-gray-500">{subtitle}</p>
          )}
          {trendDirection && (
            <div className="flex items-center gap-1 mt-1">
              <svg
                className={clsx("h-3 w-3", scheme.trend[trendDirection])}
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d={
                    trendDirection === "up"
                      ? "M5 15l7-7 7 7"
                      : "M19 9l-7 7-7-7"
                  }
                />
              </svg>
              <span
                className={clsx(
                  "text-xs font-medium",
                  scheme.trend[trendDirection]
                )}
              >
                {Math.abs(trend)}%
              </span>
            </div>
          )}
        </div>
        <div className={clsx("p-3 rounded-xl", scheme.bg)}>
          <svg
            className={clsx("h-6 w-6", scheme.icon)}
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.5}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d={iconPath}
            />
          </svg>
        </div>
      </div>
    </div>
  );
}

export default function StatsCards({ stats }) {
  if (!stats) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 animate-pulse"
          >
            <div className="h-3 bg-gray-200 rounded w-20 mb-3" />
            <div className="h-7 bg-gray-200 rounded w-12" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <StatCard
        title="Total Models"
        value={stats.total_models ?? 0}
        subtitle={
          stats.models_this_week
            ? `${stats.models_this_week} this week`
            : undefined
        }
        icon="models"
        color="blue"
        trend={stats.models_trend}
      />
      <StatCard
        title="Experiments"
        value={stats.total_experiments ?? 0}
        subtitle={
          stats.runs_this_week
            ? `${stats.runs_this_week} runs this week`
            : undefined
        }
        icon="experiments"
        color="green"
        trend={stats.experiments_trend}
      />
      <StatCard
        title="Active Deployments"
        value={stats.active_deployments ?? 0}
        subtitle={
          stats.total_deployments
            ? `${stats.total_deployments} total`
            : undefined
        }
        icon="deployments"
        color="purple"
        trend={stats.deployments_trend}
      />
      <StatCard
        title="Active Alerts"
        value={stats.active_alerts ?? 0}
        subtitle={
          stats.critical_alerts
            ? `${stats.critical_alerts} critical`
            : undefined
        }
        icon="alerts"
        color="amber"
        trend={stats.alerts_trend}
      />
    </div>
  );
}
