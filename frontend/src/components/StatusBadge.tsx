import React from "react";

const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  scheduled: { label: "Scheduled", cls: "bg-slate-100 text-slate-700 border-slate-200" },
  sent: { label: "Sent (awaiting confirmation)", cls: "bg-sky-50 text-sky-800 border-sky-200" },
  delivered: { label: "Delivered", cls: "bg-teal-50 text-teal-800 border-teal-200" },
  acknowledged_taken: { label: "Reported Taken", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  reported_not_taken: { label: "Reported Not Taken", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  deferred: { label: "Remind Later", cls: "bg-indigo-50 text-indigo-800 border-indigo-200" },
  no_response: { label: "No Response", cls: "bg-orange-50 text-orange-800 border-orange-200" },
  unconfirmed: { label: "Unconfirmed", cls: "bg-orange-100 text-orange-900 border-orange-300" },
  failed_delivery: { label: "Delivery Failed", cls: "bg-rose-50 text-rose-800 border-rose-200" },
  ready: { label: "Ready", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  storyboard_ready: { label: "Slideshow Ready", cls: "bg-teal-50 text-teal-800 border-teal-200" },
  unconfigured: { label: "Provider Not Configured", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  failed: { label: "Failed", cls: "bg-rose-50 text-rose-800 border-rose-200" },
  revoked: { label: "Consent Revoked", cls: "bg-slate-200 text-slate-700 border-slate-300" },
  active: { label: "Active", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  paused: { label: "Paused", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  deactivated: { label: "Deactivated", cls: "bg-slate-100 text-slate-600 border-slate-200" },
  granted: { label: "Consent Granted", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  pending: { label: "Pending", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  queued: { label: "Queued", cls: "bg-sky-50 text-sky-800 border-sky-200" },
  initiated: { label: "Call Initiated", cls: "bg-sky-50 text-sky-800 border-sky-200" },
};

export const StatusBadge: React.FC<{ status: string; className?: string }> = ({ status, className = "" }) => {
  const info = STATUS_MAP[status] || {
    label: status.replace(/_/g, " "),
    cls: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${info.cls} ${className}`}>
      {info.label}
    </span>
  );
};

export const AiGeneratedBadge: React.FC<{ label?: string }> = ({ label = "AI-Generated" }) => (
  <span className="inline-flex items-center gap-1 rounded-full border border-[#176B87]/25 bg-[#DAFFFB]/70 px-2 py-0.5 text-[11px] font-semibold text-[#176B87]">
    <span className="h-1.5 w-1.5 rounded-full bg-[#176B87]" />
    {label}
  </span>
);
