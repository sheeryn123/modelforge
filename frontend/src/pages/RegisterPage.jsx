import React from "react";
import { useNavigate } from "react-router-dom";
import RegisterForm from "../components/Auth/RegisterForm";
import toast from "react-hot-toast";

export default function RegisterPage() {
  const navigate = useNavigate();

  return (
    <RegisterForm
      onSuccess={() => {
        toast.success("Account created! Please sign in.");
        navigate("/login", { replace: true });
      }}
    />
  );
}
