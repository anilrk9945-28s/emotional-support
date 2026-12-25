import React, { useEffect, useState } from "react";
import { PhoneCall, AlertOctagon } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getPatientStrings } from "../../i18n/patientStrings";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Patient, EmergencyContact } from "../../types";

export const PatientContactPage: React.FC = () => {
  const { profile } = useAuth();
  const s = getPatientStrings((profile as Patient | null)?.preferred_language);
  const [contacts, setContacts] = useState<EmergencyContact[]>([]);
  const [loading, setLoading] = useState(true);
  const [sosSent, setSosSent] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    apiRequest<{ contacts: EmergencyContact[] }>("/emergency/contacts")
      .then((r) => setContacts(r.contacts))
      .finally(() => setLoading(false));
  }, []);

  const triggerSos = async () => {
    if (!window.confirm("Send an urgent SOS alert to your family right now?")) return;
    setSending(true);
    try {
      const res = await apiRequest("/emergency/sos", { method: "POST", body: JSON.stringify({}) });
      setSosSent(res.message);
    } finally {
      setSending(false);
    }
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-extrabold text-[#18323D]">{s.contact_family}</h1>

      <button
        onClick={triggerSos}
        disabled={sending}
        className="flex w-full items-center justify-center gap-3 rounded-3xl bg-rose-600 px-6 py-7 text-2xl font-extrabold text-white shadow-xl hover:bg-rose-700 disabled:opacity-60"
      >
        <AlertOctagon className="h-9 w-9" /> {sending ? "Sending Alert..." : s.sos}
      </button>

      {sosSent && (
        <div role="alert" className="rounded-2xl border-2 border-rose-400 bg-rose-50 p-5 text-lg font-bold text-rose-900">
          {sosSent} For immediate emergency ambulance/police in India, dial <strong>112</strong> or <strong>108</strong>.
        </div>
      )}

      <div className="space-y-3">
        {contacts.map((c) => (
          <a
            key={c.id}
            href={`tel:${c.phone_number}`}
            className="flex items-center justify-between gap-4 rounded-3xl border-2 border-[#176B87]/20 bg-white p-6 shadow-sm hover:border-[#176B87]"
          >
            <div>
              <p className="text-2xl font-bold text-[#18323D]">{c.name}</p>
              <p className="text-base text-[#536E7A]">{c.relationship} • {c.phone_number}</p>
            </div>
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#176B87] text-white shrink-0">
              <PhoneCall className="h-7 w-7" />
            </span>
          </a>
        ))}

        <a
          href="tel:112"
          className="flex items-center justify-between gap-4 rounded-3xl border-2 border-rose-200 bg-rose-50 p-5"
        >
          <div>
            <p className="text-xl font-bold text-rose-900">National Emergency (India)</p>
            <p className="text-base text-rose-700">Dial 112 • Ambulance: 108</p>
          </div>
          <PhoneCall className="h-7 w-7 text-rose-700" />
        </a>
      </div>
    </div>
  );
};
