import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { apiRequest, getAccessToken, setTokens, clearTokens } from "../api/client";
import type { User, Guardian, Patient } from "../types";

interface AuthState {
  user: User | null;
  profile: Guardian | Patient | null;
  loading: boolean;
  loginGuardian: (email: string, password: string) => Promise<void>;
  registerGuardian: (payload: Record<string, any>) => Promise<void>;
  loginPatient: (mobile_number: string, access_pin: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<Guardian | Patient | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshProfile = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setProfile(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<{ user: User; profile: Guardian | Patient }>("/auth/me");
      setUser(data.user);
      setProfile(data.profile);
    } catch {
      clearTokens();
      setUser(null);
      setProfile(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const loginGuardian = async (email: string, password: string) => {
    const data = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setProfile(data.profile);
  };

  const registerGuardian = async (payload: Record<string, any>) => {
    const data = await apiRequest("/auth/register/guardian", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setProfile(data.guardian);
  };

  const loginPatient = async (mobile_number: string, access_pin: string) => {
    const data = await apiRequest("/auth/login/patient", {
      method: "POST",
      body: JSON.stringify({ mobile_number, access_pin }),
    });
    setTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setProfile(data.patient);
  };

  const logout = async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // ignore if token already expired
    }
    clearTokens();
    setUser(null);
    setProfile(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, profile, loading, loginGuardian, registerGuardian, loginPatient, logout, refreshProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
