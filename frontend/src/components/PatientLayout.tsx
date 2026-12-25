import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { Home, History, Heart, PhoneCall, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { getPatientStrings } from "../i18n/patientStrings";
import { Logo } from "./Logo";
import type { Patient } from "../types";

export const PatientLayout: React.FC = () => {
  const { profile, logout } = useAuth();
  const navigate = useNavigate();
  const patient = profile as Patient | null;
  const s = getPatientStrings(patient?.preferred_language);

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const navItems = [
    { to: "/patient", icon: Home, label: s.back_home, end: true },
    { to: "/patient/history", icon: History, label: s.history },
    { to: "/patient/memories", icon: Heart, label: s.memories },
    { to: "/patient/contact", icon: PhoneCall, label: s.contact_family },
  ];

  return (
    <div className="min-h-screen bg-[#F5FAFC] text-[#18323D] flex flex-col">
      {/* Simple high-contrast accessible header */}
      <header className="sticky top-0 z-30 bg-[#176B87] text-white shadow-md">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-4">
          <Logo light />
          <div className="flex items-center gap-3">
            <span className="hidden sm:inline text-base font-semibold text-[#DAFFFB]">
              {s.greeting}, {patient?.affectionate_name || patient?.full_name}
            </span>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 px-3.5 py-2 text-sm font-semibold text-white hover:bg-white/25"
              aria-label={s.logout}
            >
              <LogOut className="h-4 w-4" /> {s.logout}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-6 pb-28">
        <Outlet />
      </main>

      {/* Large accessible bottom navigation */}
      <nav
        aria-label="Patient Navigation"
        className="fixed bottom-0 left-0 right-0 z-30 border-t-2 border-[#176B87]/20 bg-white shadow-lg"
      >
        <div className="mx-auto grid max-w-3xl grid-cols-4">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-1 py-3 px-2 text-center text-xs sm:text-sm font-bold transition ${
                  isActive
                    ? "bg-[#176B87] text-white"
                    : "text-[#18323D] hover:bg-[#F5FAFC]"
                }`
              }
            >
              <item.icon className="h-6 w-6" />
              <span className="line-clamp-1">{item.label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
};
