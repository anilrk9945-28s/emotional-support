import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { GuardianLayout } from "./components/GuardianLayout";
import { PatientLayout } from "./components/PatientLayout";

import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { PatientLoginPage } from "./pages/PatientLoginPage";

import { DashboardPage } from "./pages/guardian/DashboardPage";
import { PatientsPage } from "./pages/guardian/PatientsPage";
import { PatientDetailPage } from "./pages/guardian/PatientDetailPage";
import { MedicationsPage } from "./pages/guardian/MedicationsPage";
import { FamilyVoicePage } from "./pages/guardian/FamilyVoicePage";
import { FamilyMemoriesPage } from "./pages/guardian/FamilyMemoriesPage";
import { NotificationsPage } from "./pages/guardian/NotificationsPage";
import { ReportsPage } from "./pages/guardian/ReportsPage";
import { EmergencyPage } from "./pages/guardian/EmergencyPage";
import { SettingsPage } from "./pages/guardian/SettingsPage";

import { PatientHomePage } from "./pages/patient/PatientHomePage";
import { PatientHistoryPage } from "./pages/patient/PatientHistoryPage";
import { PatientMemoriesPage } from "./pages/patient/PatientMemoriesPage";
import { PatientContactPage } from "./pages/patient/PatientContactPage";

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/patient-login" element={<PatientLoginPage />} />

          {/* Guardian Portal */}
          <Route
            element={
              <ProtectedRoute role="guardian">
                <GuardianLayout />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/patients" element={<PatientsPage />} />
            <Route path="/patients/:id" element={<PatientDetailPage />} />
            <Route path="/medications" element={<MedicationsPage />} />
            <Route path="/family-voice" element={<FamilyVoicePage />} />
            <Route path="/family-memories" element={<FamilyMemoriesPage />} />
            <Route path="/notifications" element={<NotificationsPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/emergency" element={<EmergencyPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>

          {/* Patient Portal */}
          <Route
            path="/patient"
            element={
              <ProtectedRoute role="patient">
                <PatientLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<PatientHomePage />} />
            <Route path="history" element={<PatientHistoryPage />} />
            <Route path="memories" element={<PatientMemoriesPage />} />
            <Route path="contact" element={<PatientContactPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
