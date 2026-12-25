import React, { useState, useEffect, useRef } from "react";
import { NavLink, Outlet, useNavigate, Link } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  Pill,
  Mic,
  Heart,
  Bell,
  BarChart3,
  PhoneCall,
  Settings,
  LogOut,
  Menu,
  X,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../api/client";
import { Logo } from "./Logo";
import type { Guardian } from "../types";

const NAV_ITEMS = [
  { to: "/dashboard", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/patients", icon: Users, label: "Patients" },
  { to: "/medications", icon: Pill, label: "Medications" },
  { to: "/family-voice", icon: Mic, label: "My Family Voice" },
  { to: "/family-memories", icon: Heart, label: "Family Memories" },
  { to: "/notifications", icon: Bell, label: "Notifications" },
  { to: "/reports", icon: BarChart3, label: "Reports" },
  { to: "/emergency", icon: PhoneCall, label: "Emergency Contacts" },
  { to: "/settings", icon: Settings, label: "Settings & Privacy" },
];

export const GuardianLayout: React.FC = () => {
  const { profile, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const lastUnreadRef = useRef(0);
  const guardian = profile as Guardian | null;

  useEffect(() => {
    const poll = () => {
      apiRequest<{ unread_count: number; notifications: { subject: string; body: string }[] }>("/notifications")
        .then((res) => {
          setUnreadCount(res.unread_count || 0);
          if (
            res.unread_count > lastUnreadRef.current &&
            typeof Notification !== "undefined" &&
            Notification.permission === "granted" &&
            res.notifications?.[0]
          ) {
            new Notification(res.notifications[0].subject, { body: res.notifications[0].body.slice(0, 140) });
          }
          lastUnreadRef.current = res.unread_count || 0;
        })
        .catch(() => {});
    };
    poll();
    const timer = window.setInterval(poll, 20000);
    return () => window.clearInterval(timer);
  }, []);

  const enableBrowserAlerts = () => {
    if (typeof Notification !== "undefined" && Notification.permission === "default") {
      Notification.requestPermission().catch(() => {});
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-[#176B87]/10">
      <div className="flex items-center justify-between px-5 py-5 border-b border-[#176B87]/10">
        <Logo />
        <button onClick={() => setOpen(false)} className="lg:hidden rounded-lg p-1.5 text-[#536E7A] hover:bg-slate-100">
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                isActive
                  ? "bg-[#176B87] text-white shadow-sm"
                  : "text-[#18323D]/80 hover:bg-[#F5FAFC] hover:text-[#176B87]"
              }`
            }
          >
            <item.icon className="h-4.5 w-4.5 shrink-0" />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-[#176B87]/10 p-4 space-y-3">
        <div className="rounded-xl bg-[#F5FAFC] p-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#176B87]">
            <ShieldCheck className="h-3.5 w-3.5" /> Guardian Portal
          </div>
          <p className="mt-1 truncate text-sm font-semibold text-[#18323D]">{guardian?.full_name || "Guardian"}</p>
          <p className="truncate text-xs text-[#536E7A]">{guardian?.email}</p>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-[#536E7A] transition hover:bg-rose-50 hover:text-rose-700 hover:border-rose-200"
        >
          <LogOut className="h-4 w-4" /> Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F5FAFC]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block sticky top-0 h-screen">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {open && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/40" onClick={() => setOpen(false)} />
          <div className="relative z-10 w-72 max-w-[85vw]">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#176B87]/10 bg-white/85 px-4 py-3 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setOpen(true)}
              className="rounded-lg p-2 text-[#176B87] hover:bg-[#F5FAFC] lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:block">
              <p className="text-xs font-medium text-[#536E7A]">Your Family's Voice, Their Everyday Companion</p>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <Link
              to="/notifications"
              onClick={enableBrowserAlerts}
              className="relative inline-flex items-center gap-1.5 rounded-full border border-[#176B87]/20 bg-[#F5FAFC] px-3 py-1.5 text-xs font-semibold text-[#176B87] hover:bg-[#DAFFFB]/60"
            >
              <Bell className="h-3.5 w-3.5" />
              <span>Alerts</span>
              {unreadCount > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-rose-600 px-1.5 text-[10px] font-bold text-white">
                  {unreadCount}
                </span>
              )}
            </Link>
            <span className="hidden md:inline-flex items-center rounded-full bg-[#DAFFFB]/70 px-3 py-1 text-xs font-semibold text-[#176B87]">
              Not a substitute for medical care
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto animate-fadeIn">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
