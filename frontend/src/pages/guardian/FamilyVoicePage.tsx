import React, { useEffect, useState } from "react";
import { ShieldCheck, Trash2, Sparkles, Star, Ban, Volume2, Info, RotateCcw, CheckCircle2, Mic } from "lucide-react";
import { apiRequest } from "../../api/client";
import { VoiceRecorder } from "../../components/VoiceRecorder";
import { AuthAudioPlayer } from "../../components/AuthMedia";
import { StatusBadge, AiGeneratedBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import { LANGUAGES_META, EMOTIONAL_TONES_META, speakWithBestVoice } from "../../i18n/patientStrings";
import type { Patient, VoiceSample, VoiceModel } from "../../types";

export const FamilyVoicePage: React.FC = () => {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [selectedPatient, setSelectedPatient] = useState("");
  const [samples, setSamples] = useState<VoiceSample[]>([]);
  const [models, setModels] = useState<VoiceModel[]>([]);
  const [loading, setLoading] = useState(true);

  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [audioDuration, setAudioDuration] = useState<number | null>(null);
  const [speakerName, setSpeakerName] = useState("");
  const [speakerRel, setSpeakerRel] = useState("Daughter");
  const [language, setLanguage] = useState("kn");
  const [consentChecked, setConsentChecked] = useState(false);
  const [uploading, setUploading] = useState(false);

  const [cloning, setCloning] = useState(false);
  const [selectedSampleIds, setSelectedSampleIds] = useState<string[]>([]);
  const [modelName, setModelName] = useState("");

  // Rich custom reminder composer state
  const [composeSlot, setComposeSlot] = useState("morning");
  const [composeTone, setComposeTone] = useState("loving");
  const [composeMedicine, setComposeMedicine] = useState("daily tablets");
  const [composeCustomNote, setComposeCustomNote] = useState("Please take your tablets with warm water.");
  const [testText, setTestText] = useState<string | null>(null);
  const [testAudioId, setTestAudioId] = useState<string | null>(null);
  const [ttsHint, setTtsHint] = useState<string | null>(null);

  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (pid?: string) => {
    try {
      const pRes = await apiRequest<{ patients: Patient[] }>("/patients");
      setPatients(pRes.patients);
      const activePid = pid || selectedPatient || pRes.patients[0]?.id || "";
      setSelectedPatient(activePid);
      if (activePid) {
        const pt = pRes.patients.find((p) => p.id === activePid);
        if (pt && !pid) setLanguage(pt.preferred_language || "en");
        const [sRes, mRes] = await Promise.all([
          apiRequest<{ samples: VoiceSample[] }>(`/voices/samples?patient_id=${activePid}`),
          apiRequest<{ models: VoiceModel[] }>(`/voices/models?patient_id=${activePid}`),
        ]);
        setSamples(sRes.samples);
        setModels(mRes.models);
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const uploadSample = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    if (!audioFile) return setError("Please record or upload an audio file first.");
    if (!consentChecked) return setError("Explicit speaker authorization is required.");
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("patient_id", selectedPatient);
      fd.append("speaker_name", speakerName);
      fd.append("speaker_relationship", speakerRel);
      fd.append("language", language);
      fd.append("consent_authorized", "true");
      if (audioDuration) fd.append("duration_seconds", String(audioDuration));
      fd.append("audio", audioFile);

      await apiRequest("/voices/samples", { method: "POST", body: fd });
      setMessage("Authorized voice recording stored securely in private storage!");
      setAudioFile(null);
      setSpeakerName("");
      setConsentChecked(false);
      await loadData(selectedPatient);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const reauthorizeSample = async (sample: VoiceSample) => {
    if (!window.confirm(`Confirm that ${sample.speaker_name} re-authorizes CareBridge AI to use this voice recording?`)) return;
    setError(null);
    try {
      const res = await apiRequest(`/voices/samples/${sample.id}/reauthorize`, {
        method: "POST",
        body: JSON.stringify({ consent_authorized: true }),
      });
      setMessage(res.message);
      await loadData(selectedPatient);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const setDefaultRealVoiceNote = async (sample: VoiceSample) => {
    setError(null);
    try {
      const res = await apiRequest(`/voices/samples/${sample.id}/set-default-note`, { method: "POST" });
      setMessage(res.message);
      await loadData(selectedPatient);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const deleteSample = async (id: string) => {
    if (!window.confirm("Delete this private voice recording permanently?")) return;
    await apiRequest(`/voices/samples/${id}`, { method: "DELETE" });
    setSelectedSampleIds((prev) => prev.filter((x) => x !== id));
    await loadData(selectedPatient);
  };

  const createVoiceModel = async () => {
    setError(null);
    setMessage(null);
    if (!selectedSampleIds.length) return setError("Select at least one active authorized voice sample below.");
    setCloning(true);
    try {
      const res = await apiRequest("/voices/models/clone", {
        method: "POST",
        body: JSON.stringify({
          patient_id: selectedPatient,
          sample_ids: selectedSampleIds,
          display_name: modelName || undefined,
          language,
          is_default: true,
        }),
      });
      setMessage(res.model.status_message || "Voice model request submitted.");
      await loadData(selectedPatient);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setCloning(false);
    }
  };

  const setDefaultModel = async (id: string) => {
    await apiRequest(`/voices/models/${id}/default`, { method: "POST" });
    await loadData(selectedPatient);
  };

  const revokeModel = async (id: string) => {
    if (!window.confirm("Revoke speaker consent and delete this voice model?")) return;
    await apiRequest(`/voices/models/${id}/revoke`, {
      method: "POST",
      body: JSON.stringify({ reason: "Revoked via Family Voice panel" }),
    });
    setMessage("Voice consent revoked and model removed.");
    await loadData(selectedPatient);
  };

  const generateCustomReminder = async () => {
    setError(null);
    setMessage(null);
    setTtsHint(null);
    try {
      const res = await apiRequest("/voices/test-synthesize", {
        method: "POST",
        body: JSON.stringify({
          patient_id: selectedPatient,
          language,
          slot_label: composeSlot,
          emotional_tone: composeTone,
          medicine_name: composeMedicine || "daily tablets",
          custom_note: composeCustomNote,
        }),
      });
      setTestText(res.text);
      setTestAudioId(res.audio.status === "ready" ? res.audio.id : null);
      if (res.audio.status === "ready") {
        setMessage("AI cloned voice audio synthesized and ready to play!");
      } else {
        setMessage(res.audio.status_message);
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleBrowserSpeak = (txt: string) => {
    setTtsHint(null);
    const result = speakWithBestVoice(txt, language, 0.9);
    if (!result.started) {
      setTtsHint("Browser speech synthesis is unavailable in this browser.");
    } else if (!result.hasMatchingVoice) {
      const langName = LANGUAGES_META.find((l) => l.code === language)?.name || language;
      setTtsHint(
        `Your computer/browser doesn't have a native ${langName} voice installed, so it may sound robotic. ` +
          `Tip: Click "Use on Patient Reminders" on your real recorded voice note above, OR add VOICE_PROVIDER_API_KEY in Settings for natural AI voice cloning!`
      );
    } else {
      setTtsHint(`Playing via installed browser voice: ${result.voiceName}`);
    }
  };

  if (loading) return <LoadingSpinner />;

  const defaultVoiceSample = samples.find((s) => s.is_default_note && s.consent_status === "active");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">My Family Voice</h1>
          <p className="text-sm text-[#536E7A]">
            Record your real voice for patient reminders and compose loving, caring custom tablet reminders in 5 languages.
          </p>
        </div>
        {patients.length > 0 && (
          <select
            className="cb-input w-64"
            value={selectedPatient}
            onChange={(e) => {
              const pid = e.target.value;
              setSelectedPatient(pid);
              const pt = patients.find((p) => p.id === pid);
              if (pt) setLanguage(pt.preferred_language || "en");
              loadData(pid);
            }}
          >
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name} ({p.preferred_language.toUpperCase()})
              </option>
            ))}
          </select>
        )}
      </div>

      <div className="flex items-start gap-2.5 rounded-2xl border border-[#176B87]/20 bg-[#DAFFFB]/40 p-4 text-xs text-[#18323D]">
        <Info className="h-4 w-4 text-[#176B87] mt-0.5 shrink-0" />
        <span>
          <strong>Two ways to deliver your voice:</strong> (1) Click <strong>“Use on Patient Reminders”</strong> on any
          real recorded sample to play your actual voice note inside the Patient Portal immediately (no API key needed!).
          (2) Connect <strong>ElevenLabs (VOICE_PROVIDER_API_KEY)</strong> in Settings to generate AI-cloned spoken
          messages from your custom text. Synthesized messages are always labeled <strong>AI-Generated</strong>.
        </span>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {message && <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-900">{message}</div>}

      {/* 1. Upload / Record Form */}
      <form onSubmit={uploadSample} className="glass-card rounded-3xl p-6 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-[#18323D] flex items-center gap-2">
          <Mic className="h-4 w-4 text-[#176B87]" /> 1. Record or Upload Authorized Family Voice Sample
        </h2>
        <VoiceRecorder onAudioReady={(file, dur) => { setAudioFile(file); setAudioDuration(dur); }} />

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold">Speaker Full Name *</label>
            <input required className="cb-input" value={speakerName} onChange={(e) => setSpeakerName(e.target.value)} placeholder="e.g., Sani / Priya" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Relationship</label>
            <input className="cb-input" value={speakerRel} onChange={(e) => setSpeakerRel(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Reminder Language</label>
            <select className="cb-input" value={language} onChange={(e) => setLanguage(e.target.value)}>
              {LANGUAGES_META.map((l) => (
                <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
              ))}
            </select>
          </div>
        </div>

        <label className="flex items-start gap-2.5 rounded-xl bg-[#F5FAFC] p-3.5 text-xs text-[#18323D] cursor-pointer">
          <input type="checkbox" checked={consentChecked} onChange={(e) => setConsentChecked(e.target.checked)} className="mt-0.5 h-4 w-4 text-[#176B87]" />
          <span>
            <strong className="inline-flex items-center gap-1"><ShieldCheck className="h-3.5 w-3.5 text-[#176B87]" /> Explicit Authorization:</strong>{" "}
            I confirm the speaker named above has explicitly consented to storing this voice recording for medication reminders and optional AI voice cloning.
          </span>
        </label>

        <button type="submit" disabled={uploading || !selectedPatient} className="cb-btn-primary">
          {uploading ? "Saving securely..." : "Save Authorized Voice Sample"}
        </button>
      </form>

      {/* 2. Saved Authorized Samples */}
      <section className="glass-card rounded-3xl p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold text-[#18323D]">2. Saved Voice Samples ({samples.length})</h2>
          {samples.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <input
                className="cb-input py-2 w-48 text-xs"
                placeholder="Voice model label"
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
              />
              <button onClick={createVoiceModel} disabled={cloning} className="cb-btn-primary py-2 text-xs">
                <Sparkles className="h-3.5 w-3.5" /> {cloning ? "Submitting..." : "Create Cloned Voice Model"}
              </button>
            </div>
          )}
        </div>

        {samples.length === 0 ? (
          <p className="text-sm text-[#536E7A]">No voice recordings uploaded yet for this patient.</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {samples.map((s) => {
              const isRevoked = s.consent_status !== "active";
              return (
                <div
                  key={s.id}
                  className={`rounded-2xl border p-4 space-y-3 ${
                    s.is_default_note ? "border-emerald-300 bg-emerald-50/30" : isRevoked ? "border-amber-200 bg-amber-50/30" : "border-slate-200 bg-white"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <label className="flex items-start gap-2.5 cursor-pointer">
                      <input
                        type="checkbox"
                        disabled={isRevoked}
                        checked={selectedSampleIds.includes(s.id)}
                        onChange={(e) =>
                          setSelectedSampleIds((prev) =>
                            e.target.checked ? [...prev, s.id] : prev.filter((x) => x !== s.id)
                          )
                        }
                        className="mt-1 h-4 w-4 text-[#176B87]"
                      />
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <p className="text-sm font-bold text-[#18323D]">
                            {s.speaker_name} ({s.speaker_relationship})
                          </p>
                          {s.is_default_note && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                              <CheckCircle2 className="h-3 w-3" /> Active Voice Note
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-[#536E7A]">
                          {s.original_filename} • {s.language.toUpperCase()} • Consent:{" "}
                          <strong className={isRevoked ? "text-amber-700" : "text-emerald-700"}>{s.consent_status}</strong>
                        </p>
                      </div>
                    </label>
                    <button onClick={() => deleteSample(s.id)} className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" title="Delete sample">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <AuthAudioPlayer apiPath={`/voices/samples/${s.id}/stream`} />

                  <div className="flex flex-wrap gap-2">
                    {isRevoked ? (
                      <button onClick={() => reauthorizeSample(s)} className="cb-btn-primary py-1.5 px-3 text-xs">
                        <RotateCcw className="h-3.5 w-3.5" /> Re-authorize Consent
                      </button>
                    ) : !s.is_default_note ? (
                      <button onClick={() => setDefaultRealVoiceNote(s)} className="cb-btn-secondary py-1.5 px-3 text-xs">
                        <Star className="h-3.5 w-3.5" /> Use on Patient Reminders
                      </button>
                    ) : (
                      <span className="text-xs font-semibold text-emerald-800">
                        Attached to this patient&apos;s active reminders!
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* 3. Rich Custom Voice Reminder Composer */}
      <section className="glass-card rounded-3xl p-6 shadow-sm space-y-5">
        <div>
          <h2 className="text-base font-bold text-[#18323D]">3. Custom Emotional Voice Reminder Composer</h2>
          <p className="text-xs text-[#536E7A]">
            Type what you want to say (e.g., “Please take your tablets with warm water”) and pick an emotional tone to preview and synthesize.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold">Language</label>
            <select className="cb-input" value={language} onChange={(e) => setLanguage(e.target.value)}>
              {LANGUAGES_META.map((l) => (
                <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Time of Day</label>
            <select className="cb-input" value={composeSlot} onChange={(e) => setComposeSlot(e.target.value)}>
              <option value="morning">Morning</option>
              <option value="afternoon">Afternoon</option>
              <option value="evening">Evening</option>
              <option value="night">Night</option>
              <option value="custom">Custom Reminder</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Tablet / Medicine Name</label>
            <input
              className="cb-input"
              value={composeMedicine}
              onChange={(e) => setComposeMedicine(e.target.value)}
              placeholder="e.g., Morning tablets"
            />
          </div>
        </div>

        {/* 8 rich emotional tone buttons */}
        <div>
          <label className="mb-2 block text-xs font-semibold">Choose Emotional Voice Tone (8 Options)</label>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {EMOTIONAL_TONES_META.map((t) => (
              <button
                key={t.value}
                type="button"
                onClick={() => setComposeTone(t.value)}
                className={`rounded-xl border p-2.5 text-left transition ${
                  composeTone === t.value
                    ? "border-[#176B87] bg-[#176B87] text-white shadow-sm"
                    : "border-slate-200 bg-white text-[#18323D] hover:border-[#64CCC5]"
                }`}
              >
                <span className="block text-xs font-bold">{t.label}</span>
                <span className={`block text-[10px] ${composeTone === t.value ? "text-white/80" : "text-[#536E7A]"}`}>
                  {t.hint}
                </span>
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold">Custom Message to Speak (Optional)</label>
          <input
            className="cb-input"
            value={composeCustomNote}
            onChange={(e) => setComposeCustomNote(e.target.value)}
            placeholder="e.g., Take your tablets after food and drink warm water. I will call you tonight!"
          />
        </div>

        <div className="flex flex-wrap gap-3">
          <button onClick={generateCustomReminder} disabled={!selectedPatient} className="cb-btn-primary">
            <Sparkles className="h-4 w-4" /> Generate Voice Reminder Preview
          </button>
        </div>

        {testText && (
          <div className="rounded-2xl border border-[#176B87]/20 bg-[#F5FAFC] p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AiGeneratedBadge label={`AI-Generated • ${composeTone.replace(/_/g, " ")}`} />
              </div>
              <button
                type="button"
                onClick={() => handleBrowserSpeak(testText)}
                className="cb-btn-secondary py-1.5 px-3 text-xs"
              >
                <Volume2 className="h-3.5 w-3.5" /> Play Preview Voice
              </button>
            </div>
            <p className="text-sm font-medium leading-relaxed text-[#18323D]">{testText}</p>
            {ttsHint && <p className="rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-900">{ttsHint}</p>}
            {testAudioId && (
              <div className="space-y-1">
                <p className="text-xs font-semibold text-emerald-800">Cloned Family Voice Audio:</p>
                <AuthAudioPlayer apiPath={`/reminders/audio/${testAudioId}/stream`} />
              </div>
            )}
            {defaultVoiceSample && !testAudioId && (
              <div className="space-y-1 border-t border-slate-200 pt-2.5">
                <p className="text-xs font-semibold text-[#176B87]">
                  Real Recorded Family Voice Note ({defaultVoiceSample.speaker_name}):
                </p>
                <AuthAudioPlayer apiPath={`/voices/samples/${defaultVoiceSample.id}/stream`} />
              </div>
            )}
          </div>
        )}

        {/* Existing Voice Models */}
        {models.length > 0 && (
          <div className="space-y-3 border-t border-slate-100 pt-4">
            <h3 className="text-sm font-bold text-[#18323D]">Saved Cloned Voice Models</h3>
            {models.map((m) => (
              <div key={m.id} className="rounded-2xl border border-slate-200 bg-white p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-bold text-[#18323D]">{m.display_name}</p>
                    <StatusBadge status={m.status} />
                    <AiGeneratedBadge />
                    {m.is_default && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-[#FFB86B]/25 px-2 py-0.5 text-[11px] font-bold text-[#18323D]">
                        <Star className="h-3 w-3" /> Default
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-[#536E7A]">{m.status_message || m.disclosure}</p>
                </div>
                <div className="flex items-center gap-2">
                  {m.status === "ready" && !m.is_default && (
                    <button onClick={() => setDefaultModel(m.id)} className="cb-btn-secondary py-1.5 px-3 text-xs">Set Default</button>
                  )}
                  {m.status !== "revoked" && (
                    <button onClick={() => revokeModel(m.id)} className="cb-btn-danger py-1.5 px-3 text-xs">
                      <Ban className="h-3.5 w-3.5" /> Revoke Consent
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
