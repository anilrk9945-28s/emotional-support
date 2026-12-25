import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getPatientStrings } from "../../i18n/patientStrings";
import { StatusBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Patient, MedicationEvent } from "../../types";

export const PatientHistoryPage: React.FC = () => {
  const { profile } = useAuth();
  const s = getPatientStrings((profile as Patient | null)?.preferred_language);
  const [events, setEvents] = useState<MedicationEvent[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<{ events: MedicationEvent[] }>("/reminders/events?limit=40")
      .then((r) => setEvents(r.events))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-extrabold text-[#18323D]">{s.history}</h1>
      {events.length === 0 ? (
        <p className="rounded-3xl bg-white p-8 text-center text-lg text-[#536E7A]">{s.no_reminders}</p>
      ) : (
        <div className="space-y-3">
          {events.map((ev) => (
            <div key={ev.id} className="rounded-2xl bg-white p-5 shadow-sm border border-[#176B87]/15 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xl font-bold text-[#18323D]">{ev.medicine_name}</p>
                <p className="text-base text-[#536E7A]">{ev.scheduled_local_date} at {ev.scheduled_local_time}</p>
              </div>
              <StatusBadge status={ev.status} className="text-sm px-3 py-1" />
            </div>
          ))}
        </div>
      )}
      <p className="text-center text-xs text-[#536E7A]">{s.reported_note}</p>
    </div>
  );
};
