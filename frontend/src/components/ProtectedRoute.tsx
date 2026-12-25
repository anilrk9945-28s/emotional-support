import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import type { UserRole } from "../types";
import { LoadingSpinner } from "./LoadingSpinner";

export const ProtectedRoute: React.FC<{ role: UserRole; children: React.ReactNode }> = ({ role, children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingSpinner fullScreen />;
  if (!user) return <Navigate to={role === "patient" ? "/patient-login" : "/login"} replace />;
  if (user.role !== role) {
    return <Navigate to={user.role === "patient" ? "/patient" : "/dashboard"} replace />;
  }
  return <>{children}</>;
};
