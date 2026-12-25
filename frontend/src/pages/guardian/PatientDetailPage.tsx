import React, { useEffect, useState, useCallback } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { ArrowLeft, Download, Trash2, Volume2, Save } from "lucide-react";
import { apiRequest, downloadAuthenticatedFile } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import { LANGUAGES_META, getSpeechLang } from "../../i18n/patientStrings";
import type { Patient, Medication, MedicationEvent } from "../../types";

export const PatientDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [patient, setPatient] = useState<Patient | null>(null);
  const [meds, setMeds] = useState<Medication[]>([]);
  const [events, setEvents] = useState<MedicationEvent[]>([]);
  const [langPreview, setLangPreview] = useState<any>(null);
  const [editLang, setEditLang] = useState("en");
  const [editTone, setEditTone] = useState("loving");
  const [wait1, setWait1] = useState(15);
  const [wait2, setWait2] = useState(15);
  const [sendFollowup, setSendFollowup] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      const [pRes, mRes, eRes] = await Promise.all([
        apiRequest<{ patient: Patient }>(`/patients/${id}`),
        apiRequest<{ medications: Medication[] }>(`/medications?patient_id=${id}`),
        apiRequest<{ events: MedicationEvent[] }>(`/reminders/events?patient_id=${id}&limit=25`),
      ]);
      setPatient(pRes.patient);
      setEditLang(pRes.patient.preferred_language);
      setEditTone(pRes.patient.emotional_tone);
      setWait1(pRes.patient.response_wait_minutes);
      setWait2(pRes.patient.followup_wait_minutes);
      setSendFollowup(pRes.patient.send_followup_reminder);
      setMeds(mRes.medications);
      setEvents(eRes.events);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const fetchPreview = async (lang: string, tone: string) => {
    const res = await apiRequest("/i18n/preview", {
      method: "POST",
      body: JSON.stringify({
        language: lang,
        emotional_tone: tone,
        patient_name: patient?.affectionate_name || patient?.full_name,
        slot_label: "morning",
        medicine_name: meds[0]?.medicine_name || "Morning Medicine",
      }),
    });
    setLangPreview(res.preview);
  };

  useEffect(() => {
    if (patient) fetchPreview(editLang, editTone);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editLang, editTone, patient?.id]);

  const savePreferences = async () => {
    if (!patient) return;
    setSaving(true);
    setMsg(null);
    try {
      await apiRequest(`/patients/${patient.id}`, {
        method: "PUT",
        body: JSON.stringify({
          preferred_language: editLang,
          emotional_tone: editTone,
          response_wait_minutes: wait1,
          followup_wait_minutes: wait2,
          send_followup_reminder: sendFollowup,
        }),
      });
      setMsg("Language and escalation settings saved.");
      await load();
    } finally {
      setSaving(false);
    }
  };

  const speakPreview = () => {
    if (!langPreview || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(langPreview.message_text);
    u.lang = getSpeechLang(editLang);
    u.rate = 0.92;
    window.speechSynthesis.speak(u);
  };

  const handleDelete = async () => {
    if (!patient) return;
    if (!window.confirm(`Permanently delete ALL records and private media for ${patient.full_name}?`)) return;
    await apiRequest(`/patients/${patient.id}`, { method: "DELETE" });
    navigate("/patients");
  };

  if (loading) return <LoadingSpinner />;
  if (!patient) return <p className="text-rose-600">Patient not found.</p>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/patients" className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#176B87] hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Patients
          </Link>
          <h1 className="mt-1 text-2xl font-bold text-[#18323D]">{patient.full_name}</h1>
          <p className="text-sm text-[#536E7A]">
            {patient.mobile_number} • {patient.device_type} • {patient.timezone}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadAuthenticatedFile(`/patients/${patient.id}/export`, `${patient.full_name}_carebridge_export.json`)}
            className="cb-btn-secondary py-2 text-xs"
          >
            <Download className="h-4 w-4" /> Export Data
          </button>
          <button onClick={handleDelete} className="cb-btn-danger py-2 text-xs">
            <Trash2 className="h-4 w-4" /> Delete Patient Data
          </button>
        </div>
      </div>

      {msg && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</div>}

      {/* Multilingual Preview & Escalation Rules */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="glass-card rounded-2xl p-6 space-y-4">
          <h2 className="text-base font-bold text-[#18323D]">Language &amp; Tone Configuration (Live Preview)</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Language</label>
              <select className="cb-input" value={editLang} onChange={(e) => setEditLang(e.target.value)}>
                {LANGUAGES_META.map((l) => (
                  <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Emotional Tone</label>
              <select className="cb-input" value={editTone} onChange={(e) => setEditTone(e.target.value)}>
                <option value="loving">Loving</option>
                <option value="caring">Caring</option>
                <option value="encouraging">Encouraging</option>
                <option value="calm">Calm</option>
                <option value="cheerful">Cheerful</option>
              </select>
            </div>
          </div>

          {langPreview && (
            <div className="rounded-xl bg-[#F5FAFC] p-4 space-y-2 border border-[#176B87]/15">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#176B87]">Natural Preview</span>
                <button type="button" onClick={speakPreview} className="inline-flex items-center gap-1 text-xs font-semibold text-[#176B87] hover:underline">
                  <Volume2 className="h-3.5 w-3.5" /> Browser Read-Aloud
                </button>
              </div>
              <p className="text-sm text-[#18323D]">{langPreview.message_text}</p>
              <p className="text-xs text-[#536E7A]"><strong>SMS Preview:</strong> {langPreview.sms_text}</p>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2 pt-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Wait before follow-up (min)</label>
              <input type="number" min={5} max={120} className="cb-input" value={wait1} onChange={(e) => setWait1(Number(e.target.value))} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Wait before guardian alert (min)</label>
              <input type="number" min={5} max={120} className="cb-input" value={wait2} onChange={(e) => setWait2(Number(e.target.value))} />
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs text-[#536E7A]">
            <input type="checkbox" checked={sendFollowup} onChange={(e) => setSendFollowup(e.target.checked)} />
            Send a gentle follow-up reminder before alerting guardians on no response
          </label>
          <button onClick={savePreferences} disabled={saving} className="cb-btn-primary">
            <Save className="h-4 w-4" /> {saving ? "Saving..." : "Save Configuration"}
          </button>
        </section>

        <section className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#18323D]">Active Medications ({meds.length})</h2>
            <Link to="/medications" className="text-xs font-semibold text-[#176B87] hover:underline">Manage</Link>
          </div>
          {meds.length === 0 ? (
            <p className="text-sm text-[#536E7A]">No medications configured yet.</p>
          ) : (
            <div className="space-y-3">
              {meds.map((m) => (
                <div key={m.id} className="rounded-xl bg-[#F5FAFC] p-3.5 border border-slate-100">
                  <div className="flex items-center justify-between">
                    <p className="font-semibold text-sm">{m.medicine_name}</p>
                    <StatusBadge status={m.status} />
                  </div>
                  <p className="text-xs text-[#536E7A] mt-0.5">{m.dosage} • {m.schedules.map((s) => s.reminder_time).join(", ")}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Patient Event History */}
      <section className="glass-card rounded-2xl p-6 space-y-4">
        <h2 className="text-base font-bold text-[#18323D]">Recent Medication Events</h2>
        {events.length === 0 ? (
          <p className="text-sm text-[#536E7A]">No events recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs uppercase text-[#536E7A]">
                  <th className="py-2 pr-4">Date &amp; Time</th>
                  <th className="py-2 pr-4">Medicine</th>
                  <th className="py-2 pr-4">Slot</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2">Channel</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {events.map((ev) => (
                  <tr key={ev.id}>
                    <td className="py-2.5 pr-4">{ev.scheduled_local_date} {ev.scheduled_local_time}</td>
                    <td className="py-2.5 pr-4 font-medium">{ev.medicine_name}</td>
                    <td className="py-2.5 pr-4 capitalize">{ev.slot_label}</td>
                    <td className="py-2.5 pr-4"><StatusBadge status={ev.status} /></td>
                    <td className="py-2.5 text-xs text-[#536E7A]">{ev.response_channel || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
