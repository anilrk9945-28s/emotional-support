import React, { useEffect, useState } from "react";
import { CheckCheck, RefreshCw, PhoneCall, Bell } from "lucide-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { NotificationLog, TelephonyCallLog } from "../../types";

export const NotificationsPage: React.FC = () => {
  const [tab, setTab] = useState<"alerts" | "calls">("alerts");
  const [notifications, setNotifications] = useState<NotificationLog[]>([]);
  const [calls, setCalls] = useState<TelephonyCallLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [checkingId, setCheckingId] = useState<string | null>(null);
  const [dlrMsg, setDlrMsg] = useState<string | null>(null);

  const load = async () => {
    try {
      const [nRes, cRes] = await Promise.all([
        apiRequest<{ notifications: NotificationLog[] }>("/notifications"),
        apiRequest<{ call_logs: TelephonyCallLog[] }>("/notifications/calls"),
      ]);
      setNotifications(nRes.notifications);
      setCalls(cRes.call_logs);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const markAllRead = async () => {
    await apiRequest("/notifications/read-all", { method: "POST" });
    await load();
  };

  const retry = async (id: string) => {
    await apiRequest(`/notifications/${id}/retry`, { method: "POST" });
    await load();
  };

  const checkDelivery = async (id: string) => {
    setCheckingId(id);
    setDlrMsg(null);
    try {
      const res = await apiRequest<{ message: string }>(`/notifications/${id}/check-delivery`, { method: "POST" });
      setDlrMsg(res.message);
      await load();
    } catch (e: any) {
      setDlrMsg(e.message);
    } finally {
      setCheckingId(null);
    }
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">Notifications &amp; Communication Logs</h1>
          <p className="text-sm text-[#536E7A]">Track caregiver alerts, retries, and outbound IVR call attempts.</p>
        </div>
        {tab === "alerts" && (
          <button onClick={markAllRead} className="cb-btn-secondary py-2 text-xs">
            <CheckCheck className="h-4 w-4" /> Mark All Read
          </button>
        )}
      </div>

      <div className="flex gap-2">
        <button onClick={() => setTab("alerts")} className={tab === "alerts" ? "cb-btn-primary py-2 text-xs" : "cb-btn-secondary py-2 text-xs"}>
          <Bell className="h-4 w-4" /> Guardian Alerts ({notifications.length})
        </button>
        <button onClick={() => setTab("calls")} className={tab === "calls" ? "cb-btn-primary py-2 text-xs" : "cb-btn-secondary py-2 text-xs"}>
          <PhoneCall className="h-4 w-4" /> IVR Call Logs ({calls.length})
        </button>
      </div>

      {dlrMsg && (
        <div className="rounded-xl border border-[#176B87]/20 bg-[#F5FAFC] px-4 py-2.5 text-xs text-[#18323D]">
          {dlrMsg}
        </div>
      )}

      {tab === "alerts" ? (
        notifications.length === 0 ? (
          <div className="glass-card rounded-2xl p-8 text-center text-sm text-[#536E7A]">No notifications logged yet.</div>
        ) : (
          <div className="space-y-3">
            {notifications.map((n) => (
              <div key={n.id} className={`glass-card rounded-2xl p-5 space-y-2 ${!n.is_read ? "border-l-4 border-l-[#176B87]" : ""}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold text-[#18323D]">{n.subject}</p>
                    <p className="text-[11px] text-[#536E7A]">
                      {n.alert_type.replace(/_/g, " ")} • {n.channel.toUpperCase()} • {new Date(n.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={n.status} />
                    {n.channel === "sms" && n.provider === "fast2sms" && n.provider_message_id && (
                      <button
                        onClick={() => checkDelivery(n.id)}
                        disabled={checkingId === n.id}
                        className="cb-btn-secondary py-1 px-2.5 text-xs"
                      >
                        <RefreshCw className="h-3 w-3" /> {checkingId === n.id ? "Checking..." : "Check DLR"}
                      </button>
                    )}
                    {(n.status === "failed" || n.status === "unconfigured") && (
                      <button onClick={() => retry(n.id)} className="cb-btn-secondary py-1 px-2.5 text-xs">
                        <RefreshCw className="h-3 w-3" /> Retry
                      </button>
                    )}
                  </div>
                </div>
                <p className="whitespace-pre-line text-sm text-[#536E7A]">{n.body}</p>
                {n.channel === "sms" && n.provider_message_id && (
                  <p className="text-[11px] text-[#536E7A]">
                    Fast2SMS request_id: <code className="rounded bg-slate-100 px-1.5 py-0.5">{n.provider_message_id}</code>
                  </p>
                )}
                {n.error_message && (
                  <p className="rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-800">{n.error_message}</p>
                )}
              </div>
            ))}
          </div>
        )
      ) : calls.length === 0 ? (
        <div className="glass-card rounded-2xl p-8 text-center text-sm text-[#536E7A]">No outbound telephony calls logged yet.</div>
      ) : (
        <div className="glass-card overflow-x-auto rounded-2xl p-5">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-xs uppercase text-[#536E7A]">
                <th className="py-2 pr-4">To Number</th>
                <th className="py-2 pr-4">Provider</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">DTMF</th>
                <th className="py-2">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {calls.map((c) => (
                <tr key={c.id}>
                  <td className="py-2.5 pr-4 font-medium">{c.to_number}</td>
                  <td className="py-2.5 pr-4 capitalize">{c.provider}</td>
                  <td className="py-2.5 pr-4"><StatusBadge status={c.status} /></td>
                  <td className="py-2.5 pr-4">{c.dtmf_digit || "—"}</td>
                  <td className="py-2.5 text-xs text-[#536E7A]">{c.error_message || c.provider_call_sid || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
