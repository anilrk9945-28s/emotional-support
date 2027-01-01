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
    SMS_PROVIDER: "fast2sms",
    FAST2SMS_API_KEY: "",
    FAST2SMS_ROUTE: "q",
    FAST2SMS_DLT_MESSAGE_ID: "",
    SMS_PROVIDER_API_KEY: "",
    SMS_PROVIDER_API_SECRET: "",
    SMS_SENDER_ID: "",
    TELEPHONY_PROVIDER: "twilio",
    TELEPHONY_ACCOUNT_SID: "",
    TELEPHONY_PROVIDER_API_KEY: "",
    TELEPHONY_PROVIDER_API_SECRET: "",
    TELEPHONY_FROM_NUMBER: "",
    VOICE_PROVIDER: "elevenlabs",
    VOICE_PROVIDER_API_KEY: "",
  });
  const [savingCreds, setSavingCreds] = useState(false);
  const [verifyingService, setVerifyingService] = useState<string | null>(null);
  const [testRecipientEmail, setTestRecipientEmail] = useState("");
  const [testRecipientPhone, setTestRecipientPhone] = useState("");
  const [testResult, setTestResult] = useState<{
    service: string;
    ok: boolean;
    message: string;
    status?: string;
    route?: string | null;
    http_status?: number | null;
    request_id?: string | null;
    masked_to?: string | null;
    raw_response_message?: string | null;
    failure_reason?: string | null;
    delivery_report_available?: boolean;
  } | null>(null);
  const [checkingDlr, setCheckingDlr] = useState(false);
  const [dlrResult, setDlrResult] = useState<{ ok: boolean; status: string; message: string } | null>(null);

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
        FAST2SMS_API_KEY: "",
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

  const verifyConnection = async (service: string) => {
    setTestResult(null);
    setVerifyingService(service);
    try {
      const res = await apiRequest<{ ok: boolean; message: string; integrations: IntegrationStatusMap }>(
        `/guardians/integrations/verify/${service}`,
        { method: "POST" }
      );
      if (res.integrations) setIntegrations(res.integrations);
      setTestResult({ service, ok: true, message: res.message });
    } catch (e: any) {
      setTestResult({ service, ok: false, message: e.message });
      await loadAll();
    } finally {
      setVerifyingService(null);
    }
  };

  const checkSmsDlr = async (requestId: string) => {
    setCheckingDlr(true);
    setDlrResult(null);
    try {
      const res = await apiRequest<{ ok: boolean; status: string; message: string }>(
        `/guardians/integrations/sms/delivery-report/${encodeURIComponent(requestId)}`
      );
      setDlrResult({ ok: res.ok, status: res.status, message: res.message });
    } catch (e: any) {
      setDlrResult({ ok: false, status: "failed", message: e.message });
    } finally {
      setCheckingDlr(false);
    }
  };

  const runLiveTest = async (service: "email" | "sms" | "telephony_ivr" | "voice_cloning") => {
    if (service === "telephony_ivr" || service === "voice_cloning") {
      return verifyConnection(service);
    }
    setTestResult(null);
    setDlrResult(null);
    try {
      const body =
        service === "email"
          ? { to: testRecipientEmail }
          : { to: testRecipientPhone };
      const res = await apiRequest<any>(`/guardians/integrations/test/${service}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      if (res.integrations) setIntegrations(res.integrations);
      setTestResult({
        service,
        ok: true,
        message: res.message,
        status: res.status,
        route: res.route,
        http_status: res.http_status,
        request_id: res.request_id,
        masked_to: res.masked_to,
        raw_response_message: res.raw_response_message,
        failure_reason: res.failure_reason,
        delivery_report_available: res.delivery_report_available,
      });
    } catch (e: any) {
      setTestResult({ service, ok: false, message: e.message });
      await loadAll();
    }
  };

  const statusBadgeFor = (status?: string, configured?: boolean, tested?: boolean) => {
    const resolved = status || (configured && tested ? "connected" : "needs_credentials");
    if (resolved === "connected") {
      return { label: "Connected", cls: "bg-emerald-100 text-emerald-800" };
    }
    if (resolved === "connection_failed") {
      return { label: "Connection Failed", cls: "bg-rose-100 text-rose-800" };
    }
    if (resolved === "disabled") {
      return { label: "Disabled", cls: "bg-slate-200 text-slate-700" };
    }
    return { label: "Needs Credentials", cls: "bg-amber-100 text-amber-800" };
  };

  const deleteAccount = async () => {
    const typed = window.prompt("Type DELETE to permanently delete your guardian account:");
    if (typed !== "DELETE") return;
    await apiRequest("/auth/account", { method: "DELETE", body: JSON.stringify({ confirm: "DELETE" }) });
    await logout();
    navigate("/");
  };

  if (loading || !profile) return <LoadingSpinner />;

  const isVercel = Boolean(integrations.video_generation?.is_vercel);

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
            Status only shows <strong>Connected</strong> after an actual connection test passes. Optional integrations never block core reminders, email alerts, or Web Push.
          </p>
          <div className="space-y-2.5">
            {Object.entries(integrations).map(([key, info]) => {
              const badge = statusBadgeFor(info.status, info.configured, info.tested);
              const canVerify = key !== "storage";
              return (
                <div key={key} className="rounded-xl bg-[#F5FAFC] p-3 flex flex-col gap-2 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-bold capitalize text-[#18323D]">
                        {key.replace(/_/g, " ")}
                        {info.optional && (
                          <span className="ml-1.5 text-[10px] font-normal text-[#536E7A]">(Optional)</span>
                        )}
                      </p>
                      <p className="text-[#536E7A]">
                        {info.provider || info.backend}
                        {info.status_message ? ` • ${info.status_message}` : ""}
                      </p>
                    </div>
                    <span className={`rounded-full px-2.5 py-0.5 font-semibold shrink-0 ${badge.cls}`}>
                      {badge.label}
                    </span>
                  </div>
                  {canVerify && (
                    <div className="flex justify-end">
                      <button
                        type="button"
                        disabled={verifyingService === key}
                        onClick={() => verifyConnection(key)}
                        className="rounded-lg border border-[#176B87]/25 bg-white px-2.5 py-1 text-[11px] font-semibold text-[#176B87] hover:bg-[#DAFFFB]/40 disabled:opacity-60"
                      >
                        {verifyingService === key ? "Testing..." : "Test Connection"}
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </div>

      {/* Live Credential Configuration Form */}
      <form onSubmit={saveCredentials} className="glass-card rounded-3xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-[#18323D]">
              {isVercel
                ? "Test Live Providers (Configure Keys in Vercel)"
                : "Connect Live Providers (Saves to backend/.env)"}
            </h2>
            <p className="text-xs text-[#536E7A]">
              {isVercel
                ? "Vercel serverless uses a read-only filesystem, so add or update secrets in Vercel Project Settings → Environment Variables and redeploy. Use the Test buttons below to verify them."
                : "Leave any field blank to keep its existing value. Secrets are write-only and never sent back to the browser."}
            </p>
          </div>
        </div>
        {isVercel && (
          <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900 space-y-1">
            <p className="font-semibold">Required Vercel Environment Variables (no secrets stored in browser):</p>
            <p>
              <strong>Email (Gmail SMTP):</strong> <code>SMTP_HOST</code>, <code>SMTP_PORT</code>,{" "}
              <code>SMTP_USERNAME</code>, <code>SMTP_PASSWORD</code> (16-char App Password)
            </p>
            <p>
              <strong>SMS (Optional — Fast2SMS):</strong> <code>FAST2SMS_API_KEY</code>, <code>FAST2SMS_ROUTE</code> (<code>q</code> or <code>dlt</code>)
            </p>
            <p>
              <strong>Web Push (Optional — VAPID):</strong> <code>VAPID_PUBLIC_KEY</code>, <code>VAPID_PRIVATE_KEY</code>
            </p>
          </div>
        )}

        {testResult && (
          <div
            className={`rounded-xl border px-4 py-3 text-sm space-y-2 ${
              testResult.ok ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            <div className="flex items-start gap-2">
              {testResult.ok ? <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0" /> : <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />}
              <div className="space-y-1">
                <p>
                  <strong className="capitalize">{testResult.service.replace(/_/g, " ")} test:</strong> {testResult.message}
                </p>
                {testResult.service === "sms" && (testResult.request_id || testResult.http_status || testResult.route) && (
                  <p className="text-xs opacity-90">
                    {testResult.status ? `Status: ${testResult.status.toUpperCase()}` : ""}
                    {testResult.route ? ` • Route: ${testResult.route}` : ""}
                    {testResult.http_status ? ` • HTTP: ${testResult.http_status}` : ""}
                    {testResult.masked_to ? ` • To: ${testResult.masked_to}` : ""}
                    {testResult.request_id ? ` • request_id: ${testResult.request_id}` : ""}
                  </p>
                )}
              </div>
            </div>
            {testResult.delivery_report_available && testResult.request_id && (
              <div className="flex flex-wrap items-center gap-2 pl-6">
                <button
                  type="button"
                  disabled={checkingDlr}
                  onClick={() => checkSmsDlr(testResult.request_id!)}
                  className="rounded-lg border border-[#176B87]/30 bg-white px-2.5 py-1 text-xs font-semibold text-[#176B87] hover:bg-[#DAFFFB]/40 disabled:opacity-60"
                >
                  {checkingDlr ? "Checking DLR..." : "Check Delivery Report"}
                </button>
                {dlrResult && (
                  <span className="text-xs font-semibold">
                    {dlrResult.status.toUpperCase()} — {dlrResult.message}
                  </span>
                )}
              </div>
            )}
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
            <div>
              <h3 className="text-sm font-bold text-[#18323D]">2. SMS Gateway (Fast2SMS India / Twilio / MSG91)</h3>
              <p className="text-[11px] text-[#536E7A]">
                Fast2SMS Quick (<code>q</code>) requires a ₹100+ transaction on your account. DLT (<code>dlt</code>) requires approved Sender ID and short Fast2SMS Message ID (not the 19-digit DLT template ID).
              </p>
            </div>
            <div className="flex items-center gap-2">
              <input
                className="cb-input py-1.5 w-44 text-xs"
                placeholder="+919876543210"
                value={testRecipientPhone}
                onChange={(e) => setTestRecipientPhone(e.target.value)}
              />
              <button type="button" onClick={() => runLiveTest("sms")} className="cb-btn-secondary py-1.5 px-3 text-xs">
                <Send className="h-3 w-3" /> Send Test SMS
              </button>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <select className="cb-input text-xs" value={creds.SMS_PROVIDER} onChange={(e) => setCreds({ ...creds, SMS_PROVIDER: e.target.value })}>
              <option value="fast2sms">Fast2SMS (India)</option>
              <option value="twilio">Twilio</option>
              <option value="msg91">MSG91 (India)</option>
            </select>
            {creds.SMS_PROVIDER === "fast2sms" ? (
              <>
                <select className="cb-input text-xs" value={creds.FAST2SMS_ROUTE} onChange={(e) => setCreds({ ...creds, FAST2SMS_ROUTE: e.target.value })}>
                  <option value="q">Route: Quick SMS (q)</option>
                  <option value="dlt">Route: DLT SMS (dlt)</option>
                </select>
                <input
                  type="password"
                  className="cb-input text-xs"
                  placeholder="Fast2SMS API Key"
                  value={creds.FAST2SMS_API_KEY}
                  onChange={(e) => setCreds({ ...creds, FAST2SMS_API_KEY: e.target.value })}
                />
              </>
            ) : (
              <>
                <input className="cb-input text-xs" placeholder="Account SID / Auth Key" value={creds.SMS_PROVIDER_API_KEY} onChange={(e) => setCreds({ ...creds, SMS_PROVIDER_API_KEY: e.target.value })} />
                <input type="password" className="cb-input text-xs" placeholder="Auth Token (Twilio)" value={creds.SMS_PROVIDER_API_SECRET} onChange={(e) => setCreds({ ...creds, SMS_PROVIDER_API_SECRET: e.target.value })} />
              </>
            )}
          </div>
          {creds.SMS_PROVIDER === "fast2sms" && creds.FAST2SMS_ROUTE === "dlt" && (
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                className="cb-input text-xs"
                placeholder="Approved DLT Sender ID (3–6 chars, e.g. CAREBR)"
                value={creds.SMS_SENDER_ID}
                onChange={(e) => setCreds({ ...creds, SMS_SENDER_ID: e.target.value })}
              />
              <input
                className="cb-input text-xs"
                placeholder="Fast2SMS DLT Message ID (short ID, NOT 19-digit template ID)"
                value={creds.FAST2SMS_DLT_MESSAGE_ID}
                onChange={(e) => setCreds({ ...creds, FAST2SMS_DLT_MESSAGE_ID: e.target.value })}
              />
            </div>
          )}
          {creds.SMS_PROVIDER !== "fast2sms" && (
            <input className="cb-input text-xs max-w-xs" placeholder="From Number / Sender ID" value={creds.SMS_SENDER_ID} onChange={(e) => setCreds({ ...creds, SMS_SENDER_ID: e.target.value })} />
          )}
        </div>

        {/* Telephony IVR */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-[#18323D]">3. Keypad Phone IVR Calls (Twilio — Optional)</h3>
              <p className="text-[11px] text-[#536E7A]">
                Recommended: Account SID (AC…) + API Key SID (SK…) + API Key Secret + Twilio phone number. Legacy: AC… in API Key + Auth Token.
              </p>
            </div>
            <button type="button" onClick={() => runLiveTest("telephony_ivr")} className="cb-btn-secondary py-1.5 px-3 text-xs">
              <CheckCircle2 className="h-3 w-3" /> Test Connection (No Call)
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-4">
            <input className="cb-input text-xs" placeholder="Account SID (AC...)" value={creds.TELEPHONY_ACCOUNT_SID} onChange={(e) => setCreds({ ...creds, TELEPHONY_ACCOUNT_SID: e.target.value })} />
            <input className="cb-input text-xs" placeholder="API Key SID (SK... or AC...)" value={creds.TELEPHONY_PROVIDER_API_KEY} onChange={(e) => setCreds({ ...creds, TELEPHONY_PROVIDER_API_KEY: e.target.value })} />
            <input type="password" className="cb-input text-xs" placeholder="API Key Secret / Auth Token" value={creds.TELEPHONY_PROVIDER_API_SECRET} onChange={(e) => setCreds({ ...creds, TELEPHONY_PROVIDER_API_SECRET: e.target.value })} />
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

        <button
          type="submit"
          disabled={savingCreds || isVercel}
          title={isVercel ? "Configure environment variables in Vercel Project Settings on production deployments." : undefined}
          className="cb-btn-primary disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Save className="h-4 w-4" />{" "}
          {isVercel
            ? "Save Disabled on Vercel (Use Vercel Env Vars)"
            : savingCreds
            ? "Saving..."
            : "Save Credentials & Reload Now"}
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
