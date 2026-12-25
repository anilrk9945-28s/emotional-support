import React, { useEffect, useState } from "react";
import { Plus, Pause, Play, Ban, Trash2, ShieldAlert } from "lucide-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Patient, Medication } from "../../types";

type SlotItem = { slot_label: "morning" | "afternoon" | "evening" | "night" | "custom"; reminder_time: string };

const SLOT_DEFAULTS: Record<string, string> = {
  morning: "08:00",
  afternoon: "13:30",
  evening: "18:00",
  night: "21:00",
  custom: "10:00",
};

export const MedicationsPage: React.FC = () => {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [meds, setMeds] = useState<Medication[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const today = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({
    patient_id: "",
    medicine_name: "",
    dosage: "",
    instructions: "",
    start_date: today,
    end_date: "",
    frequency: "daily",
    notes: "",
    clinician_name: "",
    clinician_contact: "",
  });
  const [slots, setSlots] = useState<SlotItem[]>([{ slot_label: "morning", reminder_time: "08:00" }]);

  const load = async () => {
    try {
      const [pRes, mRes] = await Promise.all([
        apiRequest<{ patients: Patient[] }>("/patients"),
        apiRequest<{ medications: Medication[] }>("/medications"),
      ]);
      setPatients(pRes.patients);
      setMeds(mRes.medications);
      if (!form.patient_id && pRes.patients[0]) {
        setForm((f) => ({ ...f, patient_id: pRes.patients[0].id }));
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const addSlot = () => {
    setSlots((s) => [...s, { slot_label: "evening", reminder_time: "18:00" }]);
  };

  const removeSlot = (idx: number) => {
    setSlots((s) => s.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await apiRequest("/medications", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          end_date: form.end_date || null,
          schedules: slots.map((s) => ({ ...s, days_of_week: [0, 1, 2, 3, 4, 5, 6] })),
        }),
      });
      setShowForm(false);
      setForm({ ...form, medicine_name: "", dosage: "", instructions: "", notes: "", end_date: "", clinician_name: "", clinician_contact: "" });
      setSlots([{ slot_label: "morning", reminder_time: "08:00" }]);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const changeStatus = async (med: Medication, status: string) => {
    await apiRequest(`/medications/${med.id}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
    await load();
  };

  const removeMed = async (med: Medication) => {
    if (!window.confirm(`Delete ${med.medicine_name} schedule?`)) return;
    await apiRequest(`/medications/${med.id}`, { method: "DELETE" });
    await load();
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">Medication Management</h1>
          <p className="text-sm text-[#536E7A]">Enter prescribed medication schedules exactly as instructed by the clinician.</p>
        </div>
        <button onClick={() => setShowForm(!showForm)} disabled={patients.length === 0} className="cb-btn-primary">
          <Plus className="h-4 w-4" /> Add Medication
        </button>
      </div>

      <div className="flex items-start gap-2.5 rounded-2xl border border-[#176B87]/20 bg-[#DAFFFB]/40 p-4 text-xs text-[#18323D]">
        <ShieldAlert className="h-4 w-4 shrink-0 text-[#176B87] mt-0.5" />
        <span>
          <strong>Clinical Safety Rule:</strong> CareBridge AI never recommends medicines or generates dosages with AI.
          Only enter schedules provided by the patient&apos;s prescribing doctor.
        </span>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      {showForm && (
        <form onSubmit={handleSubmit} className="glass-card rounded-3xl p-6 shadow-soft space-y-4">
          <h2 className="text-lg font-bold">New Medication Schedule</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Patient *</label>
              <select required className="cb-input" value={form.patient_id} onChange={(e) => setForm({ ...form, patient_id: e.target.value })}>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>{p.full_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Medicine Name *</label>
              <input required className="cb-input" value={form.medicine_name} onChange={(e) => setForm({ ...form, medicine_name: e.target.value })} placeholder="e.g., Prescribed BP Tablet" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Prescribed Dosage *</label>
              <input required className="cb-input" value={form.dosage} onChange={(e) => setForm({ ...form, dosage: e.target.value })} placeholder="e.g., 1 tablet as directed" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Frequency</label>
              <select className="cb-input" value={form.frequency} onChange={(e) => setForm({ ...form, frequency: e.target.value })}>
                <option value="daily">Daily</option>
                <option value="weekdays">Weekdays Only</option>
                <option value="alternate_days">Alternate Days</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Start Date *</label>
              <input type="date" required className="cb-input" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">End Date (optional)</label>
              <input type="date" className="cb-input" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold">Instructions Entered by Guardian</label>
              <input className="cb-input" value={form.instructions} onChange={(e) => setForm({ ...form, instructions: e.target.value })} placeholder="e.g., After breakfast with warm water" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Prescribing Clinician (optional)</label>
              <input className="cb-input" value={form.clinician_name} onChange={(e) => setForm({ ...form, clinician_name: e.target.value })} placeholder="Dr. Name" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Clinician Contact (optional)</label>
              <input className="cb-input" value={form.clinician_contact} onChange={(e) => setForm({ ...form, clinician_contact: e.target.value })} placeholder="Clinic phone" />
            </div>
          </div>

          <div className="space-y-2 rounded-2xl bg-[#F5FAFC] p-4">
            <div className="flex items-center justify-between">
              <p className="text-xs font-bold text-[#18323D]">Reminder Times ({slots.length} per day)</p>
              <button type="button" onClick={addSlot} className="text-xs font-semibold text-[#176B87] hover:underline">+ Add time slot</button>
            </div>
            {slots.map((s, idx) => (
              <div key={idx} className="flex flex-wrap items-center gap-2">
                <select
                  className="cb-input w-40"
                  value={s.slot_label}
                  onChange={(e) => {
                    const slot_label = e.target.value as SlotItem["slot_label"];
                    setSlots((arr) => arr.map((item, i) => (i === idx ? { slot_label, reminder_time: SLOT_DEFAULTS[slot_label] } : item)));
                  }}
                >
                  <option value="morning">Morning</option>
                  <option value="afternoon">Afternoon</option>
                  <option value="evening">Evening</option>
                  <option value="night">Night</option>
                  <option value="custom">Custom</option>
                </select>
                <input
                  type="time"
                  required
                  className="cb-input w-36"
                  value={s.reminder_time}
                  onChange={(e) => setSlots((arr) => arr.map((item, i) => (i === idx ? { ...item, reminder_time: e.target.value } : item)))}
                />
                {slots.length > 1 && (
                  <button type="button" onClick={() => removeSlot(idx)} className="text-xs text-rose-600 hover:underline">Remove</button>
                )}
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="cb-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="cb-btn-primary">
              {saving ? "Saving..." : "Save Medication Schedule"}
            </button>
          </div>
        </form>
      )}

      {meds.length === 0 ? (
        <div className="glass-card rounded-3xl p-10 text-center text-sm text-[#536E7A]">
          No medications added yet. Click “Add Medication” to create a prescribed schedule.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {meds.map((m) => (
            <div key={m.id} className="glass-card rounded-2xl p-5 shadow-sm space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-[#18323D]">{m.medicine_name}</h3>
                  <p className="text-xs text-[#536E7A]">{m.patient_name} • {m.dosage}</p>
                </div>
                <StatusBadge status={m.status} />
              </div>
              {m.instructions && <p className="text-xs text-[#18323D] bg-[#F5FAFC] rounded-xl px-3 py-2">{m.instructions}</p>}
              <div className="flex flex-wrap gap-1.5">
                {m.schedules.map((s) => (
                  <span key={s.id} className="rounded-lg bg-[#176B87]/10 px-2.5 py-1 text-xs font-semibold text-[#176B87] capitalize">
                    {s.slot_label} • {s.reminder_time}
                  </span>
                ))}
              </div>
              <p className="text-[11px] text-[#536E7A]">
                Start: {m.start_date} {m.end_date ? `• End: ${m.end_date}` : "• Ongoing"} • {m.frequency}
              </p>
              <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-100">
                {m.status === "active" ? (
                  <button onClick={() => changeStatus(m, "paused")} className="cb-btn-secondary py-1.5 px-3 text-xs">
                    <Pause className="h-3.5 w-3.5" /> Pause
                  </button>
                ) : (
                  <button onClick={() => changeStatus(m, "active")} className="cb-btn-secondary py-1.5 px-3 text-xs">
                    <Play className="h-3.5 w-3.5" /> Resume
                  </button>
                )}
                {m.status !== "deactivated" && (
                  <button onClick={() => changeStatus(m, "deactivated")} className="cb-btn-secondary py-1.5 px-3 text-xs">
                    <Ban className="h-3.5 w-3.5" /> Deactivate
                  </button>
                )}
                <button onClick={() => removeMed(m)} className="ml-auto rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
