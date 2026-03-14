import React from "react";
import useAuthStore from "../../stores/authStore";

export default function Header() {
  const { user, logout } = useAuthStore();

  return (
    <header className="bg-white border-b border-gray-200 px-6 py-3 flex items-center justify-between">
      <div />
      <div className="flex items-center space-x-4">
        <span className="text-sm text-gray-600">
          {user?.full_name || user?.username || "User"}
        </span>
        <button
          onClick={logout}
          className="text-sm text-gray-500 hover:text-red-600 transition-colors"
        >
          Logout
        </button>
      </div>
    </header>
  );
}
