import React, { useEffect, useState } from "react";
import { PhoneCall, Plus, Trash2 } from "lucide-react";
import { apiRequest } from "../../api/client";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Patient, EmergencyContact } from "../../types";

export const EmergencyPage: React.FC = () => {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [contacts, setContacts] = useState<EmergencyContact[]>([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ patient_id: "", name: "", relationship: "Neighbor", phone_number: "", email: "", notes: "" });
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const [pRes, cRes] = await Promise.all([
        apiRequest<{ patients: Patient[] }>("/patients"),
        apiRequest<{ contacts: EmergencyContact[] }>("/emergency/contacts"),
      ]);
      setPatients(pRes.patients);
      setContacts(cRes.contacts);
      if (!form.patient_id && pRes.patients[0]) setForm((f) => ({ ...f, patient_id: pRes.patients[0].id }));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const addContact = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/emergency/contacts", { method: "POST", body: JSON.stringify(form) });
      setForm({ ...form, name: "", phone_number: "", email: "", notes: "" });
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const remove = async (id: string) => {
    await apiRequest(`/emergency/contacts/${id}`, { method: "DELETE" });
    await load();
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#18323D]">Emergency Contacts</h1>
        <p className="text-sm text-[#536E7A]">Manage trusted nearby relatives, neighbors, and doctors shown on the patient SOS page.</p>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      <form onSubmit={addContact} className="glass-card rounded-3xl p-6 space-y-4">
        <h2 className="text-base font-bold">Add Emergency Contact</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <select required className="cb-input" value={form.patient_id} onChange={(e) => setForm({ ...form, patient_id: e.target.value })}>
            {patients.map((p) => (
              <option key={p.id} value={p.id}>{p.full_name}</option>
            ))}
          </select>
          <input required className="cb-input" placeholder="Contact name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input required className="cb-input" placeholder="Phone number" value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} />
          <input className="cb-input" placeholder="Relationship" value={form.relationship} onChange={(e) => setForm({ ...form, relationship: e.target.value })} />
          <input type="email" className="cb-input" placeholder="Email (optional)" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <input className="cb-input" placeholder="Notes (optional)" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
        </div>
        <button type="submit" disabled={!patients.length} className="cb-btn-primary">
          <Plus className="h-4 w-4" /> Save Contact
        </button>
      </form>

      <div className="grid gap-4 sm:grid-cols-2">
        {contacts.map((c) => (
          <div key={c.id} className="glass-card rounded-2xl p-5 flex items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-rose-50 text-rose-600">
                <PhoneCall className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm font-bold text-[#18323D]">{c.name} <span className="font-normal text-[#536E7A]">({c.relationship})</span></p>
                <a href={`tel:${c.phone_number}`} className="text-sm font-semibold text-[#176B87] hover:underline">{c.phone_number}</a>
                {c.notes && <p className="text-xs text-[#536E7A]">{c.notes}</p>}
              </div>
            </div>
            <button onClick={() => remove(c.id)} className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600">
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
