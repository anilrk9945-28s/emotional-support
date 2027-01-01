import React, { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";
import {
  Users,
  Pill,
  CalendarClock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Bell,
  RefreshCw,
  PlugZap,
  ArrowRight,
  Info,
} from "lucide-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { IntegrationStatusMap, MedicationEvent, NotificationLog } from "../../types";

interface DashboardData {
  stats: {
    total_patients: number;
    active_medications: number;
    todays_scheduled_reminders: number;
    confirmed_acknowledgments: number;
    no_response_events: number;
    reported_not_taken_events: number;
    failed_deliveries: number;
    unread_notifications: number;
  };
  recent_notifications: NotificationLog[];
  upcoming_events: MedicationEvent[];
  patient_statuses: {
    patient_id: string;
    full_name: string;
    device_type: string;
    preferred_language: string;
    consent_status: string;
    active_medications: number;
    last_event_status: string | null;
  }[];
  integrations: IntegrationStatusMap;
  disclaimer: string;
}

export const DashboardPage: React.FC = () => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [runningTick, setRunningTick] = useState(false);
  const [tickMsg, setTickMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiRequest<DashboardData>("/reports/dashboard");
      setData(res);
      setError(null);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runSchedulerTick = async () => {
    setRunningTick(true);
    setTickMsg(null);
    try {
      const res = await apiRequest("/reminders/generate-now", { method: "POST" });
      const s = res.stats;
      setTickMsg(
        `Scheduler check complete: ${s.generated} scheduled, ${s.dispatched} dispatched, ${s.followups} follow-ups, ${s.escalated} escalated.`
      );
      await load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunningTick(false);
    }
  };

  if (loading) return <LoadingSpinner />;
  if (error) return <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-rose-700">{error}</div>;
  if (!data) return null;

  const { stats, integrations } = data;
  const isVercel = Boolean(integrations.video_generation?.is_vercel);
  const unconfigured = Object.entries(integrations).filter(
    ([k, v]) => !v.configured && k !== "storage" && v.status !== "disabled" && !v.optional
  );

  const statCards = [
    { label: "Registered Patients", value: stats.total_patients, icon: Users, color: "text-[#176B87] bg-[#176B87]/10" },
    { label: "Active Medications", value: stats.active_medications, icon: Pill, color: "text-teal-700 bg-teal-100/70" },
    { label: "Today's Scheduled", value: stats.todays_scheduled_reminders, icon: CalendarClock, color: "text-sky-700 bg-sky-100/70" },
    { label: "Reported Taken", value: stats.confirmed_acknowledgments, icon: CheckCircle2, color: "text-emerald-700 bg-emerald-100/70" },
    { label: "No-Response Events", value: stats.no_response_events, icon: AlertTriangle, color: "text-orange-700 bg-orange-100/70" },
    { label: "Reported Not Taken", value: stats.reported_not_taken_events, icon: XCircle, color: "text-amber-700 bg-amber-100/70" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">Guardian Dashboard</h1>
          <p className="text-sm text-[#536E7A]">Live metrics queried directly from your CareBridge AI database.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button onClick={runSchedulerTick} disabled={runningTick} className="cb-btn-secondary">
            <RefreshCw className={`h-4 w-4 ${runningTick ? "animate-spin" : ""}`} />
            {runningTick ? "Checking..." : "Run Reminder Check"}
          </button>
          <Link to="/patients?onboard=1" className="cb-btn-primary">
            + Add Patient
          </Link>
        </div>
      </div>

      {tickMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{tickMsg}</div>
      )}

      {/* Honest external provider readiness banner */}
      {unconfigured.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/90 p-4 flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <PlugZap className="h-5 w-5 text-amber-700 mt-0.5 shrink-0" />
            <div className="text-sm text-amber-900">
              <p className="font-semibold">
                {isVercel
                  ? "External Providers Not Configured"
                  : "Development Mode — External Providers Not Connected"}
              </p>
              <p className="mt-0.5 text-amber-800/90">
                Missing API credentials for:{" "}
                <strong>{unconfigured.map(([k]) => k.replace(/_/g, " ")).join(", ")}</strong>. Messages and calls are
                never faked as delivered. Configure keys in{" "}
                <code className="rounded bg-amber-100 px-1">
                  {isVercel ? "Vercel Project Settings → Environment Variables" : "backend/.env"}
                </code>{" "}
                to enable live delivery.
              </p>
            </div>
          </div>
          <Link to="/settings" className="text-xs font-bold text-amber-900 underline whitespace-nowrap">
            View setup status
          </Link>
        </div>
      )}

      {/* Empty onboarding prompt */}
      {stats.total_patients === 0 && (
        <div className="glass-card rounded-3xl p-8 text-center shadow-soft space-y-4">
          <h2 className="text-xl font-bold text-[#18323D]">Welcome to CareBridge AI!</h2>
          <p className="mx-auto max-w-lg text-sm text-[#536E7A]">
            Start by registering your parent or elderly family member. You can then configure their prescribed
            medication schedule, authorize family voice recordings, and upload family memories.
          </p>
          <Link to="/patients?onboard=1" className="cb-btn-primary">
            Onboard Your First Patient <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {statCards.map((c) => (
          <div key={c.label} className="glass-card rounded-2xl p-5 shadow-sm flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-[#536E7A]">{c.label}</p>
              <p className="mt-1.5 text-3xl font-extrabold text-[#18323D]">{c.value}</p>
            </div>
            <div className={`flex h-12 w-12 items-center justify-center rounded-2xl ${c.color}`}>
              <c.icon className="h-6 w-6" />
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Upcoming Reminders */}
        <section className="glass-card rounded-2xl p-5 shadow-sm lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#18323D]">Upcoming Medication Schedule</h2>
            <Link to="/medications" className="text-xs font-semibold text-[#176B87] hover:underline">
              Manage medications
            </Link>
          </div>
          {data.upcoming_events.length === 0 ? (
            <p className="rounded-xl bg-[#F5FAFC] p-6 text-center text-sm text-[#536E7A]">
              No pending reminders scheduled yet.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.upcoming_events.map((ev) => (
                <div key={ev.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div>
                    <p className="text-sm font-semibold text-[#18323D]">
                      {ev.medicine_name}{" "}
                      <span className="font-normal text-[#536E7A]">for {ev.patient_name}</span>
                    </p>
                    <p className="text-xs text-[#536E7A]">
                      {ev.scheduled_local_date} at {ev.scheduled_local_time} ({ev.slot_label})
                    </p>
                  </div>
                  <StatusBadge status={ev.status} />
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Recent Alerts */}
        <section className="glass-card rounded-2xl p-5 shadow-sm lg:col-span-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-[#18323D]">
              <Bell className="h-4 w-4 text-[#176B87]" /> Recent Alerts
              {stats.unread_notifications > 0 && (
                <span className="rounded-full bg-rose-600 px-2 py-0.5 text-[11px] font-bold text-white">
                  {stats.unread_notifications}
                </span>
              )}
            </h2>
            <Link to="/notifications" className="text-xs font-semibold text-[#176B87] hover:underline">
              View all
            </Link>
          </div>
          {data.recent_notifications.length === 0 ? (
            <p className="rounded-xl bg-[#F5FAFC] p-6 text-center text-sm text-[#536E7A]">
              No caregiver notifications yet.
            </p>
          ) : (
            <div className="space-y-2.5">
              {data.recent_notifications.map((n) => (
                <div key={n.id} className="rounded-xl border border-slate-100 bg-[#F5FAFC] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-bold text-[#18323D] truncate">{n.subject}</p>
                    <StatusBadge status={n.status} />
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-[#536E7A]">{n.body}</p>
                  <p className="mt-1 text-[10px] text-slate-400">Channel: {n.channel.toUpperCase()}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Patient communication statuses */}
      {data.patient_statuses.length > 0 && (
        <section className="glass-card rounded-2xl p-5 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-[#18323D]">Patient Communication Status</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs uppercase text-[#536E7A]">
                  <th className="py-2.5 pr-4">Patient</th>
                  <th className="py-2.5 pr-4">Device</th>
                  <th className="py-2.5 pr-4">Language</th>
                  <th className="py-2.5 pr-4">Active Meds</th>
                  <th className="py-2.5 pr-4">Consent</th>
                  <th className="py-2.5">Latest Event</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.patient_statuses.map((ps) => (
                  <tr key={ps.patient_id}>
                    <td className="py-3 pr-4 font-semibold">
                      <Link to={`/patients/${ps.patient_id}`} className="text-[#176B87] hover:underline">
                        {ps.full_name}
                      </Link>
                    </td>
                    <td className="py-3 pr-4 capitalize">{ps.device_type}</td>
                    <td className="py-3 pr-4 uppercase">{ps.preferred_language}</td>
                    <td className="py-3 pr-4">{ps.active_medications}</td>
                    <td className="py-3 pr-4"><StatusBadge status={ps.consent_status} /></td>
                    <td className="py-3">{ps.last_event_status ? <StatusBadge status={ps.last_event_status} /> : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <p className="flex items-center gap-2 text-xs text-[#536E7A]">
        <Info className="h-3.5 w-3.5 shrink-0" /> {data.disclaimer}
      </p>
    </div>
  );
};
