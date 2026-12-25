import React, { useEffect, useState } from "react";
import { Download, Info } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend } from "recharts";
import { apiRequest, downloadAuthenticatedFile } from "../../api/client";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Patient } from "../../types";

export const ReportsPage: React.FC = () => {
  const [period, setPeriod] = useState<"weekly" | "monthly">("weekly");
  const [patientId, setPatientId] = useState("");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<{ patients: Patient[] }>("/patients").then((r) => setPatients(r.patients)).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    const qs = new URLSearchParams({ period });
    if (patientId) qs.set("patient_id", patientId);
    apiRequest(`/reports/trends?${qs.toString()}`)
      .then((res) => setData(res))
      .finally(() => setLoading(false));
  }, [period, patientId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">Medication Acknowledgment Reports</h1>
          <p className="text-sm text-[#536E7A]">Weekly and monthly trends calculated strictly from actual database records.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select className="cb-input w-48 py-2 text-xs" value={patientId} onChange={(e) => setPatientId(e.target.value)}>
            <option value="">All Patients</option>
            {patients.map((p) => (
              <option key={p.id} value={p.id}>{p.full_name}</option>
            ))}
          </select>
          <button onClick={() => setPeriod("weekly")} className={period === "weekly" ? "cb-btn-primary py-2 text-xs" : "cb-btn-secondary py-2 text-xs"}>
            Weekly (7d)
          </button>
          <button onClick={() => setPeriod("monthly")} className={period === "monthly" ? "cb-btn-primary py-2 text-xs" : "cb-btn-secondary py-2 text-xs"}>
            Monthly (30d)
          </button>
          <button
            onClick={() => downloadAuthenticatedFile(`/reports/export-csv${patientId ? `?patient_id=${patientId}` : ""}`, "carebridge_report.csv")}
            className="cb-btn-secondary py-2 text-xs"
          >
            <Download className="h-4 w-4" /> Export CSV
          </button>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="glass-card rounded-2xl p-5">
              <p className="text-xs font-semibold uppercase text-[#536E7A]">Total Events</p>
              <p className="mt-1 text-3xl font-extrabold text-[#18323D]">{data.totals.total || 0}</p>
            </div>
            <div className="glass-card rounded-2xl p-5">
              <p className="text-xs font-semibold uppercase text-[#536E7A]">Reported Taken</p>
              <p className="mt-1 text-3xl font-extrabold text-emerald-700">{data.totals.acknowledged_taken || 0}</p>
            </div>
            <div className="glass-card rounded-2xl p-5">
              <p className="text-xs font-semibold uppercase text-[#536E7A]">No Response</p>
              <p className="mt-1 text-3xl font-extrabold text-orange-600">{data.totals.no_response || 0}</p>
            </div>
            <div className="glass-card rounded-2xl p-5">
              <p className="text-xs font-semibold uppercase text-[#536E7A]">Ack. Rate</p>
              <p className="mt-1 text-3xl font-extrabold text-[#176B87]">
                {data.acknowledgment_rate_pct !== null ? `${data.acknowledgment_rate_pct}%` : "N/A"}
              </p>
            </div>
          </div>

          <div className="glass-card rounded-3xl p-6 shadow-sm">
            <h2 className="mb-4 text-base font-bold text-[#18323D]">Daily Acknowledgment Breakdown</h2>
            <div className="h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="acknowledged_taken" name="Reported Taken" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="reported_not_taken" name="Not Taken" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="no_response" name="No Response" fill="#f97316" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="pending" name="Scheduled / Pending" fill="#176B87" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <p className="flex items-center gap-2 text-xs text-[#536E7A]">
            <Info className="h-3.5 w-3.5 shrink-0" /> {data.disclaimer}
          </p>
        </>
      ) : null}
    </div>
  );
};
