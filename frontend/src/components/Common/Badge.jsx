import React from "react";
import clsx from "clsx";

const variants = {
  green: "bg-green-100 text-green-800",
  blue: "bg-blue-100 text-blue-800",
  yellow: "bg-yellow-100 text-yellow-800",
  red: "bg-red-100 text-red-800",
  gray: "bg-gray-100 text-gray-800",
  purple: "bg-purple-100 text-purple-800",
};

const stageColors = {
  development: "gray",
  staging: "yellow",
  production: "green",
  archived: "red",
  active: "green",
  pending: "yellow",
  failed: "red",
  stopped: "gray",
  running: "blue",
  completed: "green",
};

export default function Badge({ children, variant, stage, className = "" }) {
  const color = variant || stageColors[stage] || stageColors[children?.toLowerCase?.()] || "gray";
  return (
    <span
      className={clsx(
        "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium",
        variants[color],
        className
      )}
    >
      {children || stage}
    </span>
  );
}
