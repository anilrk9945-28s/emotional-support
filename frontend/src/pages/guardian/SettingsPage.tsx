import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Save, ShieldCheck, PlugZap, Trash2, Globe, Send, CheckCircle2, AlertTriangle } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { LANGUAGES_META } from "../../i18n/patientStrings";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Guardian, IntegrationStatusMap } from "../../types";

export const SettingsPage: React.FC = () => {
  const { logout, refreshProfile } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState<Guardian | null>(null);
  const [integrations, setIntegrations] = useState<IntegrationStatusMap>({});
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [previewLang, setPreviewLang] = useState("kn");
  const [previewData, setPreviewData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  // Live API credentials setup form (write-only; secrets are NEVER returned by backend)
  const [creds, setCreds] = useState({
    EMAIL_PROVIDER: "smtp",
    EMAIL_FROM_ADDRESS: "",
    SMTP_HOST: "smtp.gmail.com",
    SMTP_PORT: "587",
    SMTP_USERNAME: "",
    SMTP_PASSWORD: "",
    EMAIL_API_KEY: "",
    SMS_PROVIDER: "twilio",
    SMS_PROVIDER_API_KEY: "",
    SMS_PROVIDER_API_SECRET: "",
    SMS_SENDER_ID: "",
    TELEPHONY_PROVIDER: "twilio",
    TELEPHONY_PROVIDER_API_KEY: "",
    TELEPHONY_PROVIDER_API_SECRET: "",
    TELEPHONY_FROM_NUMBER: "",
    VOICE_PROVIDER: "elevenlabs",
    VOICE_PROVIDER_API_KEY: "",
  });
  const [savingCreds, setSavingCreds] = useState(false);
  const [testRecipientEmail, setTestRecipientEmail] = useState("");
  const [testRecipientPhone, setTestRecipientPhone] = useState("");
  const [testResult, setTestResult] = useState<{ service: string; ok: boolean; message: string } | null>(null);

  const loadAll = () =>
    Promise.all([
      apiRequest<{ guardian: Guardian }>("/guardians/profile"),
      apiRequest<{ integrations: IntegrationStatusMap }>("/guardians/integrations"),
      apiRequest<{ audit_logs: any[] }>("/guardians/audit-logs"),
    ])
      .then(([p, i, a]) => {
        setProfile(p.guardian);
        setTestRecipientEmail((v) => v || p.guardian.email || "");
        setTestRecipientPhone((v) => v || p.guardian.phone || "");
        setIntegrations(i.integrations);
        setAuditLogs(a.audit_logs);
      })
      .finally(() => setLoading(false));

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    apiRequest(`/i18n/preview?language=${previewLang}`).then((r) => setPreviewData(r.preview)).catch(() => {});
  }, [previewLang]);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setMsg(null);
    setErr(null);
    await apiRequest("/guardians/profile", {
      method: "PUT",
      body: JSON.stringify({
        full_name: profile.full_name,
        phone: profile.phone,
        preferred_language: profile.preferred_language,
        notify_sms: profile.notify_sms,
        notify_email: profile.notify_email,
        notify_dashboard: profile.notify_dashboard,
      }),
    });
    await refreshProfile();
    setMsg("Profile and notification preferences saved.");
  };

  const saveCredentials = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingCreds(true);
    setMsg(null);
    setErr(null);
    try {
      const payload: Record<string, string> = {};
      Object.entries(creds).forEach(([k, v]) => {
        if (v && v.trim() !== "") payload[k] = v.trim();
      });
      const res = await apiRequest("/guardians/integrations/configure", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setIntegrations(res.integrations);
      setMsg(res.message + " You can click a Test button below to verify live delivery right now.");
      // Clear secret fields from memory/UI after save
      setCreds((c) => ({
        ...c,
        SMTP_PASSWORD: "",
        EMAIL_API_KEY: "",
        SMS_PROVIDER_API_SECRET: "",
        TELEPHONY_PROVIDER_API_SECRET: "",
        VOICE_PROVIDER_API_KEY: "",
      }));
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setSavingCreds(false);
    }
  };

  const runLiveTest = async (service: "email" | "sms" | "telephony_ivr" | "voice_cloning") => {
    setTestResult(null);
    try {
      const body =
        service === "email"
          ? { to: testRecipientEmail }
          : service === "sms" || service === "telephony_ivr"
            ? { to: testRecipientPhone }
            : {};
      const res = await apiRequest(`/guardians/integrations/test/${service}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setTestResult({ service, ok: true, message: res.message });
    } catch (e: any) {
      setTestResult({ service, ok: false, message: e.message });
    }
  };

  const deleteAccount = async () => {
    const typed = window.prompt("Type DELETE to permanently delete your guardian account:");
    if (typed !== "DELETE") return;
    await apiRequest("/auth/account", { method: "DELETE", body: JSON.stringify({ confirm: "DELETE" }) });
    await logout();
    navigate("/");
  };

  if (loading || !profile) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#18323D]">Settings, Integrations &amp; Privacy</h1>
        <p className="text-sm text-[#536E7A]">
          Connect real Email, SMS, IVR Phone Calls, and AI Voice Cloning right here—and test each channel live.
        </p>
      </div>

      {msg && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</div>}
      {err && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{err}</div>}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Profile */}
        <form onSubmit={saveProfile} className="glass-card rounded-3xl p-6 space-y-4">
          <h2 className="text-base font-bold">Guardian Profile &amp; Alert Preferences</h2>
          <input className="cb-input" value={profile.full_name} onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} placeholder="Full name" />
          <input className="cb-input" value={profile.phone || ""} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} placeholder="Phone number (e.g., +919538424599)" />
          <div className="space-y-2 text-sm text-[#536E7A]">
            <label className="flex items-center gap-2"><input type="checkbox" checked={profile.notify_dashboard} onChange={(e) => setProfile({ ...profile, notify_dashboard: e.target.checked })} /> Dashboard alerts</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={profile.notify_email} onChange={(e) => setProfile({ ...profile, notify_email: e.target.checked })} /> Email alerts</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={profile.notify_sms} onChange={(e) => setProfile({ ...profile, notify_sms: e.target.checked })} /> SMS alerts</label>
          </div>
          <button type="submit" className="cb-btn-primary">
            <Save className="h-4 w-4" /> Save Preferences
          </button>
        </form>

        {/* External Provider Status */}
        <section className="glass-card rounded-3xl p-6 space-y-4">
          <h2 className="text-base font-bold flex items-center gap-2">
            <PlugZap className="h-4 w-4 text-[#176B87]" /> External API Integration Status
          </h2>
          <p className="text-xs text-[#536E7A]">
            Real Email, SMS, IVR calls, and AI Voice Cloning require provider credentials below. Until connected, alerts stay safely in your dashboard inbox (never faked as delivered).
          </p>
          <div className="space-y-2.5">
            {Object.entries(integrations).map(([key, info]) => (
              <div key={key} className="rounded-xl bg-[#F5FAFC] p-3 flex items-center justify-between gap-2 text-xs">
                <div>
                  <p className="font-bold capitalize text-[#18323D]">{key.replace(/_/g, " ")}</p>
                  <p className="text-[#536E7A]">
                    {info.provider || info.backend} {!info.configured && info.required_env.length > 0 && `• Needs: ${info.required_env.join(", ")}`}
                  </p>
                </div>
                <span className={`rounded-full px-2.5 py-0.5 font-semibold shrink-0 ${info.configured ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                  {info.configured ? "Connected" : "Needs Credentials"}
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Live Credential Configuration Form */}
      <form onSubmit={saveCredentials} className="glass-card rounded-3xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-[#18323D]">Connect Live Providers (Saves to backend/.env)</h2>
            <p className="text-xs text-[#536E7A]">Leave any field blank to keep its existing value. Secrets are write-only and never sent back to the browser.</p>
          </div>
        </div>

        {testResult && (
          <div
            className={`rounded-xl border px-4 py-3 text-sm flex items-start gap-2 ${
              testResult.ok ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            {testResult.ok ? <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0" /> : <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />}
            <span>
              <strong className="capitalize">{testResult.service.replace(/_/g, " ")} test:</strong> {testResult.message}
            </span>
          </div>
        )}

        {/* Email SMTP / SendGrid */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[#18323D]">1. Email Alerts (Gmail App Password SMTP or SendGrid)</h3>
            <div className="flex items-center gap-2">
              <input
                className="cb-input py-1.5 w-48 text-xs"
                placeholder="Test email recipient"
                value={testRecipientEmail}
                onChange={(e) => setTestRecipientEmail(e.target.value)}
              />
              <button type="button" onClick={() => runLiveTest("email")} className="cb-btn-secondary py-1.5 px-3 text-xs">
                <Send className="h-3 w-3" /> Send Test Email
              </button>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <input className="cb-input text-xs" placeholder="SMTP Host (e.g., smtp.gmail.com)" value={creds.SMTP_HOST} onChange={(e) => setCreds({ ...creds, SMTP_HOST: e.target.value })} />
            <input className="cb-input text-xs" placeholder="SMTP Username (your Gmail)" value={creds.SMTP_USERNAME} onChange={(e) => setCreds({ ...creds, SMTP_USERNAME: e.target.value })} />
            <input type="password" className="cb-input text-xs" placeholder="SMTP App Password" value={creds.SMTP_PASSWORD} onChange={(e) => setCreds({ ...creds, SMTP_PASSWORD: e.target.value })} />
          </div>
        </div>

        {/* SMS */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[#18323D]">2. SMS Gateway (Twilio / MSG91)</h3>
            <div className="flex items-center gap-2">
              <input
                className="cb-input py-1.5 w-44 text-xs"
                placeholder="+919538424599"
                value={testRecipientPhone}
                onChange={(e) => setTestRecipientPhone(e.target.value)}
              />
              <button type="button" onClick={() => runLiveTest("sms")} className="cb-btn-secondary py-1.5 px-3 text-xs">
                <Send className="h-3 w-3" /> Send Test SMS
              </button>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-4">
            <select className="cb-input text-xs" value={creds.SMS_PROVIDER} onChange={(e) => setCreds({ ...creds, SMS_PROVIDER: e.target.value })}>
              <option value="fast2sms">Fast2SMS (India)</option>
              <option value="twilio">Twilio</option>
              <option value="msg91">MSG91 (India)</option>
            </select>
            <input className="cb-input text-xs" placeholder="Account SID / Auth Key" value={creds.SMS_PROVIDER_API_KEY} onChange={(e) => setCreds({ ...creds, SMS_PROVIDER_API_KEY: e.target.value })} />
            <input type="password" className="cb-input text-xs" placeholder="Auth Token (Twilio)" value={creds.SMS_PROVIDER_API_SECRET} onChange={(e) => setCreds({ ...creds, SMS_PROVIDER_API_SECRET: e.target.value })} />
            <input className="cb-input text-xs" placeholder="From Number / Sender ID" value={creds.SMS_SENDER_ID} onChange={(e) => setCreds({ ...creds, SMS_SENDER_ID: e.target.value })} />
          </div>
        </div>

        {/* Telephony IVR */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[#18323D]">3. Keypad Phone IVR Calls (Twilio)</h3>
            <button type="button" onClick={() => runLiveTest("telephony_ivr")} className="cb-btn-secondary py-1.5 px-3 text-xs">
              <Send className="h-3 w-3" /> Place Test Call
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <input className="cb-input text-xs" placeholder="Twilio Account SID" value={creds.TELEPHONY_PROVIDER_API_KEY} onChange={(e) => setCreds({ ...creds, TELEPHONY_PROVIDER_API_KEY: e.target.value })} />
            <input type="password" className="cb-input text-xs" placeholder="Twilio Auth Token" value={creds.TELEPHONY_PROVIDER_API_SECRET} onChange={(e) => setCreds({ ...creds, TELEPHONY_PROVIDER_API_SECRET: e.target.value })} />
            <input className="cb-input text-xs" placeholder="Twilio From Number (+1...)" value={creds.TELEPHONY_FROM_NUMBER} onChange={(e) => setCreds({ ...creds, TELEPHONY_FROM_NUMBER: e.target.value })} />
          </div>
        </div>

        {/* Voice Cloning */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[#18323D]">4. AI Voice Cloning &amp; TTS (ElevenLabs)</h3>
            <button type="button" onClick={() => runLiveTest("voice_cloning")} className="cb-btn-secondary py-1.5 px-3 text-xs">
              <CheckCircle2 className="h-3 w-3" /> Verify Key
            </button>
          </div>
          <input
            type="password"
            className="cb-input text-xs max-w-md"
            placeholder="ElevenLabs API Key (sk_...)"
            value={creds.VOICE_PROVIDER_API_KEY}
            onChange={(e) => setCreds({ ...creds, VOICE_PROVIDER_API_KEY: e.target.value })}
          />
        </div>

        <button type="submit" disabled={savingCreds} className="cb-btn-primary">
          <Save className="h-4 w-4" /> {savingCreds ? "Saving..." : "Save Credentials & Reload Now"}
        </button>
      </form>

      {/* Language Preview Module */}
      <section className="glass-card rounded-3xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold flex items-center gap-2"><Globe className="h-4 w-4 text-[#176B87]" /> Multilingual Content Preview</h2>
          <select className="cb-input w-56" value={previewLang} onChange={(e) => setPreviewLang(e.target.value)}>
            {LANGUAGES_META.map((l) => (
              <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
            ))}
          </select>
        </div>
        {previewData && (
          <div className="grid gap-3 md:grid-cols-2 text-sm">
            <div className="rounded-xl bg-[#F5FAFC] p-4">
              <p className="text-xs font-bold text-[#176B87]">Voice Reminder</p>
              <p className="mt-1">{previewData.message_text}</p>
            </div>
            <div className="rounded-xl bg-[#F5FAFC] p-4">
              <p className="text-xs font-bold text-[#176B87]">SMS &amp; Memory Video Narration</p>
              <p className="mt-1 text-xs text-[#536E7A]"><strong>SMS:</strong> {previewData.sms_text}</p>
              <p className="mt-2 text-xs text-[#536E7A]"><strong>Video:</strong> {previewData.video_narration}</p>
            </div>
          </div>
        )}
      </section>

      {/* Audit Logs */}
      <section className="glass-card rounded-3xl p-6 space-y-3">
        <h2 className="text-base font-bold flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[#176B87]" /> Recent Security Audit Logs</h2>
        <div className="max-h-60 overflow-y-auto divide-y divide-slate-100 text-xs">
          {auditLogs.map((l) => (
            <div key={l.id} className="flex flex-wrap justify-between gap-2 py-2">
              <span className="font-semibold text-[#18323D]">{l.action}</span>
              <span className="text-[#536E7A]">{l.resource_type} • {new Date(l.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Danger Zone */}
      <section className="rounded-3xl border border-rose-200 bg-rose-50/70 p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-bold text-rose-800">Delete Guardian Account</h3>
          <p className="text-xs text-rose-700">Permanently removes your login and guardian profile.</p>
        </div>
        <button onClick={deleteAccount} className="cb-btn-danger py-2 text-xs">
          <Trash2 className="h-4 w-4" /> Delete Account
        </button>
      </section>
    </div>
  );
};
