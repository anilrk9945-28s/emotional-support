import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { UserPlus, Smartphone, Phone, Trash2, KeyRound, Eye, X, CheckCircle2 } from "lucide-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import { LANGUAGES_META } from "../../i18n/patientStrings";
import type { Patient } from "../../types";

const INITIAL_FORM = {
  full_name: "",
  affectionate_name: "",
  age: "",
  date_of_birth: "",
  mobile_number: "",
  email: "",
  preferred_language: "kn",
  device_type: "keypad",
  relationship_with_guardian: "Mother",
  emergency_contact_name: "",
  emergency_contact_number: "",
  communication_preference: "voice_call",
  reminder_delivery_preference: "ivr_and_sms",
  emotional_tone: "loving",
  timezone: "Asia/Kolkata",
  large_text: true,
  high_contrast: true,
  screen_reader_friendly: true,
  consent_status: "granted",
  consent_method: "verbal_recorded",
  consent_notes: "",
  access_pin: "",
};

export const PatientsPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(searchParams.get("onboard") === "1");
  const [form, setForm] = useState(INITIAL_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [issuedPinInfo, setIssuedPinInfo] = useState<{ name: string; mobile: string; pin: string } | null>(null);

  const load = async () => {
    try {
      const res = await apiRequest<{ patients: Patient[] }>("/patients");
      setPatients(res.patients);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const res = await apiRequest("/patients", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          age: form.age ? Number(form.age) : null,
          accessibility_preferences: {
            large_text: form.large_text,
            high_contrast: form.high_contrast,
            screen_reader_friendly: form.screen_reader_friendly,
          },
        }),
      });
      setIssuedPinInfo({
        name: res.patient.full_name,
        mobile: res.patient.mobile_number,
        pin: res.issued_access_pin,
      });
      setForm(INITIAL_FORM);
      setShowModal(false);
      setSearchParams({});
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const resetPin = async (p: Patient) => {
    try {
      const res = await apiRequest(`/patients/${p.id}/reset-pin`, { method: "POST", body: JSON.stringify({}) });
      setIssuedPinInfo({ name: p.full_name, mobile: p.mobile_number, pin: res.issued_access_pin });
    } catch (err: any) {
      setError(err.message);
    }
  };

  const deletePatient = async (p: Patient) => {
    if (!window.confirm(`Permanently delete ${p.full_name} and all their medications, voice recordings, and memories?`)) return;
    try {
      await apiRequest(`/patients/${p.id}`, { method: "DELETE" });
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">Patients</h1>
          <p className="text-sm text-[#536E7A]">Manage one or multiple elderly family members across smartphones and keypad phones.</p>
        </div>
        <button onClick={() => setShowModal(true)} className="cb-btn-primary">
          <UserPlus className="h-4 w-4" /> Register New Patient
        </button>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      {issuedPinInfo && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-emerald-700 mt-0.5" />
            <div className="text-sm text-emerald-900">
              <p className="font-bold">Patient Access PIN Ready for {issuedPinInfo.name}</p>
              <p className="mt-0.5">
                Mobile: <strong>{issuedPinInfo.mobile}</strong> &nbsp;|&nbsp; PIN:{" "}
                <strong className="rounded bg-white px-2 py-0.5 font-mono text-base tracking-widest border border-emerald-300">
                  {issuedPinInfo.pin}
                </strong>
              </p>
              <p className="mt-1 text-xs text-emerald-800">
                No email required. Share this PIN if they use the smartphone Patient Portal. Save it now—it is hashed in the database.
              </p>
            </div>
          </div>
          <button onClick={() => setIssuedPinInfo(null)} className="text-xs font-semibold text-emerald-900 underline">
            Dismiss
          </button>
        </div>
      )}

      {patients.length === 0 ? (
        <div className="glass-card rounded-3xl p-10 text-center space-y-3">
          <p className="text-lg font-semibold text-[#18323D]">No patients registered yet</p>
          <p className="text-sm text-[#536E7A]">Add your mother, father, or elderly relative to get started.</p>
          <button onClick={() => setShowModal(true)} className="cb-btn-primary">
            <UserPlus className="h-4 w-4" /> Onboard First Patient
          </button>
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {patients.map((p) => (
            <div key={p.id} className="glass-card rounded-2xl p-6 shadow-sm space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-lg font-bold text-[#18323D]">{p.full_name}</h3>
                  <p className="text-xs text-[#536E7A]">
                    Called “{p.affectionate_name}” • {p.relationship_with_guardian || "Family"} {p.age ? `• ${p.age} yrs` : ""}
                  </p>
                </div>
                <StatusBadge status={p.consent_status} />
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs text-[#536E7A]">
                <div className="rounded-xl bg-[#F5FAFC] p-3">
                  <span className="block font-semibold text-[#18323D]">Device</span>
                  <span className="mt-0.5 inline-flex items-center gap-1 capitalize">
                    {p.device_type === "smartphone" ? <Smartphone className="h-3.5 w-3.5" /> : <Phone className="h-3.5 w-3.5" />}
                    {p.device_type}
                  </span>
                </div>
                <div className="rounded-xl bg-[#F5FAFC] p-3">
                  <span className="block font-semibold text-[#18323D]">Language &amp; TZ</span>
                  <span className="mt-0.5 block uppercase">{p.preferred_language} • {p.timezone}</span>
                </div>
                <div className="rounded-xl bg-[#F5FAFC] p-3">
                  <span className="block font-semibold text-[#18323D]">Mobile</span>
                  <span className="mt-0.5 block">{p.mobile_number}</span>
                </div>
                <div className="rounded-xl bg-[#F5FAFC] p-3">
                  <span className="block font-semibold text-[#18323D]">Active Meds</span>
                  <span className="mt-0.5 block">{p.active_medications_count ?? 0}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Link to={`/patients/${p.id}`} className="cb-btn-primary py-2 px-3 text-xs">
                  <Eye className="h-3.5 w-3.5" /> Open Profile
                </Link>
                <button onClick={() => resetPin(p)} className="cb-btn-secondary py-2 px-3 text-xs">
                  <KeyRound className="h-3.5 w-3.5" /> Reset PIN
                </button>
                <button
                  onClick={() => deletePatient(p)}
                  className="ml-auto rounded-xl p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  title="Delete patient data"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Onboarding Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl space-y-5">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h2 className="text-xl font-bold text-[#18323D]">Patient Onboarding</h2>
                <p className="text-xs text-[#536E7A]">No email account is required for elderly patients.</p>
              </div>
              <button onClick={() => setShowModal(false)} className="rounded-xl p-2 text-slate-500 hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold">1. Patient Full Name *</label>
                  <input required className="cb-input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="e.g., Lakshmi Devi" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Affectionate Name (used in voice reminders)</label>
                  <input className="cb-input" value={form.affectionate_name} onChange={(e) => setForm({ ...form, affectionate_name: e.target.value })} placeholder="e.g., Amma, Appa, Ajji" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">2a. Age</label>
                  <input type="number" min={1} max={125} className="cb-input" value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value })} placeholder="72" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">2b. Date of Birth (optional)</label>
                  <input type="date" className="cb-input" value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">3. Patient Mobile Number *</label>
                  <input required className="cb-input" value={form.mobile_number} onChange={(e) => setForm({ ...form, mobile_number: e.target.value })} placeholder="+91 98000 11122" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">4. Patient Email (Optional)</label>
                  <input type="email" className="cb-input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="Not required" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">5. Preferred Language *</label>
                  <select className="cb-input" value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}>
                    {LANGUAGES_META.map((l) => (
                      <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">6. Device Type *</label>
                  <select className="cb-input" value={form.device_type} onChange={(e) => setForm({ ...form, device_type: e.target.value })}>
                    <option value="keypad">Keypad Phone (IVR Calls + SMS)</option>
                    <option value="smartphone">Smartphone (App + Audio + SMS)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">7. Relationship with Guardian</label>
                  <input className="cb-input" value={form.relationship_with_guardian} onChange={(e) => setForm({ ...form, relationship_with_guardian: e.target.value })} placeholder="Mother, Father, Grandmother..." />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Emotional Tone</label>
                  <select className="cb-input" value={form.emotional_tone} onChange={(e) => setForm({ ...form, emotional_tone: e.target.value })}>
                    <option value="loving">Loving</option>
                    <option value="caring">Caring</option>
                    <option value="encouraging">Encouraging</option>
                    <option value="calm">Calm</option>
                    <option value="cheerful">Cheerful</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">8. Emergency Contact Name</label>
                  <input className="cb-input" value={form.emergency_contact_name} onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })} placeholder="Neighbor or nearby relative" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">9. Emergency Contact Number</label>
                  <input className="cb-input" value={form.emergency_contact_number} onChange={(e) => setForm({ ...form, emergency_contact_number: e.target.value })} placeholder="+91 98000 99988" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">10. Communication Preference</label>
                  <select className="cb-input" value={form.communication_preference} onChange={(e) => setForm({ ...form, communication_preference: e.target.value })}>
                    <option value="voice_call">Automated Voice Call</option>
                    <option value="sms">SMS Text Reminder</option>
                    <option value="app">Smartphone Portal</option>
                    <option value="both">Both Voice Call &amp; SMS</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">11. Reminder Delivery Preference</label>
                  <select className="cb-input" value={form.reminder_delivery_preference} onChange={(e) => setForm({ ...form, reminder_delivery_preference: e.target.value })}>
                    <option value="ivr_and_sms">IVR Call + SMS</option>
                    <option value="ivr_only">IVR Call Only</option>
                    <option value="sms_only">SMS Only</option>
                    <option value="app_and_sms">App + SMS</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">12. Time Zone</label>
                  <select className="cb-input" value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })}>
                    <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                    <option value="Asia/Dubai">Asia/Dubai (GST)</option>
                    <option value="Europe/London">Europe/London (GMT/BST)</option>
                    <option value="America/New_York">America/New_York (EST/EDT)</option>
                    <option value="America/Los_Angeles">America/Los_Angeles (PST/PDT)</option>
                    <option value="Asia/Singapore">Asia/Singapore (SGT)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Optional 4–6 Digit Patient PIN</label>
                  <input className="cb-input" maxLength={6} value={form.access_pin} onChange={(e) => setForm({ ...form, access_pin: e.target.value.replace(/\D/g, "") })} placeholder="Leave blank to auto-generate" />
                </div>
              </div>

              <div className="rounded-xl bg-[#F5FAFC] p-4 space-y-2">
                <p className="text-xs font-bold text-[#18323D]">Accessibility Preferences</p>
                <div className="flex flex-wrap gap-4 text-xs">
                  <label className="flex items-center gap-2"><input type="checkbox" checked={form.large_text} onChange={(e) => setForm({ ...form, large_text: e.target.checked })} /> Large text</label>
                  <label className="flex items-center gap-2"><input type="checkbox" checked={form.high_contrast} onChange={(e) => setForm({ ...form, high_contrast: e.target.checked })} /> High contrast</label>
                  <label className="flex items-center gap-2"><input type="checkbox" checked={form.screen_reader_friendly} onChange={(e) => setForm({ ...form, screen_reader_friendly: e.target.checked })} /> Screen-reader labels</label>
                </div>
              </div>

              <div className="rounded-xl border border-[#176B87]/20 bg-[#DAFFFB]/30 p-4 space-y-3">
                <p className="text-xs font-bold text-[#176B87]">13. Patient Consent Status &amp; Authorization Method</p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <select className="cb-input" value={form.consent_status} onChange={(e) => setForm({ ...form, consent_status: e.target.value })}>
                    <option value="granted">Consent Granted</option>
                    <option value="pending">Pending Confirmation</option>
                  </select>
                  <select className="cb-input" value={form.consent_method} onChange={(e) => setForm({ ...form, consent_method: e.target.value })}>
                    <option value="verbal_recorded">Verbal consent recorded</option>
                    <option value="written">Written signature / form</option>
                    <option value="in_app">In-app acknowledgment</option>
                    <option value="sms_otp">SMS confirmation</option>
                  </select>
                </div>
                <p className="text-[11px] text-[#536E7A]">
                  Note: Patient onboarding consent does NOT grant permission to clone anyone&apos;s voice or upload private
                  photos—separate authorization is captured inside My Family Voice and Family Memories.
                </p>
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <button type="button" onClick={() => setShowModal(false)} className="cb-btn-secondary">Cancel</button>
                <button type="submit" disabled={saving} className="cb-btn-primary">
                  {saving ? "Saving..." : "Register Patient"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
