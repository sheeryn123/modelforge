import React, { useState } from "react";
import { Link } from "react-router-dom";
import useAuthStore from "../../stores/authStore";
import Button from "../Common/Button";

const PASSWORD_MIN_LENGTH = 8;

export default function RegisterForm({ onSuccess }) {
  const { register, isLoading, error } = useAuthStore();
  const [form, setForm] = useState({
    username: "",
    email: "",
    full_name: "",
    password: "",
    confirmPassword: "",
  });
  const [localError, setLocalError] = useState(null);
  const [validationErrors, setValidationErrors] = useState({});

  const handleChange = (e) => {
    setForm({ ...form, [e.target.name]: e.target.value });
    setLocalError(null);
    setValidationErrors((prev) => ({ ...prev, [e.target.name]: null }));
  };

  const validate = () => {
    const errors = {};
    if (!form.username.trim()) errors.username = "Username is required";
    if (form.username.length < 3) errors.username = "Username must be at least 3 characters";
    if (!form.email.trim()) errors.email = "Email is required";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) errors.email = "Invalid email format";
    if (!form.full_name.trim()) errors.full_name = "Full name is required";
    if (form.password.length < PASSWORD_MIN_LENGTH)
      errors.password = `Password must be at least ${PASSWORD_MIN_LENGTH} characters`;
    if (form.password !== form.confirmPassword)
      errors.confirmPassword = "Passwords do not match";
    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    try {
      await register({
        username: form.username,
        email: form.email,
        full_name: form.full_name,
        password: form.password,
      });
      if (onSuccess) onSuccess();
    } catch (err) {
      setLocalError(
        err.response?.data?.detail || "Registration failed. Please try again."
      );
    }
  };

  const displayError = localError || error;

  const fieldClasses = (name) =>
    `w-full rounded-lg border px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent ${
      validationErrors[name] ? "border-red-300 bg-red-50" : "border-gray-300"
    }`;

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-brand-900">ModelForge</h1>
          <p className="text-sm text-gray-500 mt-2">Create your account</p>
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-6">Register</h2>

          {displayError && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
              {displayError}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="username" className="block text-sm font-medium text-gray-700 mb-1">
                Username
              </label>
              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                value={form.username}
                onChange={handleChange}
                className={fieldClasses("username")}
                placeholder="Choose a username"
              />
              {validationErrors.username && (
                <p className="mt-1 text-xs text-red-600">{validationErrors.username}</p>
              )}
            </div>

            <div>
              <label htmlFor="email" className="block text-sm font-medium text-gray-700 mb-1">
                Email
              </label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={handleChange}
                className={fieldClasses("email")}
                placeholder="you@example.com"
              />
              {validationErrors.email && (
                <p className="mt-1 text-xs text-red-600">{validationErrors.email}</p>
              )}
            </div>

            <div>
              <label htmlFor="full_name" className="block text-sm font-medium text-gray-700 mb-1">
                Full Name
              </label>
              <input
                id="full_name"
                name="full_name"
                type="text"
                autoComplete="name"
                value={form.full_name}
                onChange={handleChange}
                className={fieldClasses("full_name")}
                placeholder="Your full name"
              />
              {validationErrors.full_name && (
                <p className="mt-1 text-xs text-red-600">{validationErrors.full_name}</p>
              )}
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-gray-700 mb-1">
                Password
              </label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="new-password"
                value={form.password}
                onChange={handleChange}
                className={fieldClasses("password")}
                placeholder="Minimum 8 characters"
              />
              {validationErrors.password && (
                <p className="mt-1 text-xs text-red-600">{validationErrors.password}</p>
              )}
            </div>

            <div>
              <label htmlFor="confirmPassword" className="block text-sm font-medium text-gray-700 mb-1">
                Confirm Password
              </label>
              <input
                id="confirmPassword"
                name="confirmPassword"
                type="password"
                autoComplete="new-password"
                value={form.confirmPassword}
                onChange={handleChange}
                className={fieldClasses("confirmPassword")}
                placeholder="Repeat your password"
              />
              {validationErrors.confirmPassword && (
                <p className="mt-1 text-xs text-red-600">{validationErrors.confirmPassword}</p>
              )}
            </div>

            <Button type="submit" variant="primary" fullWidth loading={isLoading}>
              {isLoading ? "Creating account..." : "Create Account"}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-gray-500">
            Already have an account?{" "}
            <Link to="/login" className="text-brand-600 hover:text-brand-800 font-medium">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
