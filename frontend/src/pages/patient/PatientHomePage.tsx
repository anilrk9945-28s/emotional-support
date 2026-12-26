import React, { useEffect, useState, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { Volume2, CheckCircle2, XCircle, Clock, Heart } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getPatientStrings, getSpeechLang } from "../../i18n/patientStrings";
import { AuthAudioPlayer } from "../../components/AuthMedia";
import { MemoryVideoPlayerModal } from "../../components/MemoryVideoPlayerModal";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import { PatientPwaPanel } from "../../components/PatientPwaPanel";
import type { Patient, MedicationEvent, MemoryVideo } from "../../types";

export const PatientHomePage: React.FC = () => {
  const { profile } = useAuth();
  const [searchParams] = useSearchParams();
  const focusedEventId = searchParams.get("event");
  const patient = profile as Patient | null;
  const s = getPatientStrings(patient?.preferred_language);

  const [events, setEvents] = useState<MedicationEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [celebrationVideo, setCelebrationVideo] = useState<MemoryVideo | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiRequest<{ events: MedicationEvent[] }>("/reminders/events?limit=20");
      setEvents(res.events);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const listenText = (ev: MedicationEvent) => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const text =
      ev.reminder_text ||
      `${s.greeting} ${patient?.affectionate_name || ""}. ${ev.medicine_name}.`;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = getSpeechLang(ev.reminder_language || patient?.preferred_language);
    u.rate = 0.88;
    window.speechSynthesis.speak(u);
  };

  const respond = async (ev: MedicationEvent, response_type: "taken" | "not_taken" | "remind_later") => {
    setBusyId(ev.id);
    setBanner(null);
    try {
      const res = await apiRequest(`/reminders/events/${ev.id}/respond`, {
        method: "POST",
        body: JSON.stringify({ response_type, defer_minutes: 10 }),
      });
      if (response_type === "taken") {
        setBanner(s.thank_you_taken);
        if (res.memory_video) setCelebrationVideo(res.memory_video);
      } else if (response_type === "not_taken") {
        setBanner("Thank you for letting us know. Your family has been notified.");
      } else {
        setBanner("Okay! We will gently remind you again in 10 minutes.");
      }
      await load();
    } catch (err: any) {
      setBanner(err?.message || "Response already recorded or could not be saved.");
      await load();
    } finally {
      setBusyId(null);
    }
  };

  if (loading) return <LoadingSpinner />;

  const activeEvents = events.filter((e) => ["scheduled", "sent", "delivered", "deferred"].includes(e.status));

  return (
    <div className="space-y-6">
      <div className="rounded-3xl bg-white p-6 shadow-soft border-2 border-[#176B87]/15">
        <h1 className="text-3xl font-extrabold text-[#18323D]">
          {s.greeting}, {patient?.affectionate_name || patient?.full_name}!
        </h1>
        <p className="mt-1 text-lg text-[#536E7A]">{s.today_reminders}</p>
      </div>

      {banner && (
        <div
          role="status"
          className="rounded-2xl border-2 border-emerald-400 bg-emerald-50 p-5 text-lg font-bold text-emerald-900"
        >
          {banner}
        </div>
      )}

      {activeEvents.length === 0 ? (
        <div className="rounded-3xl bg-white p-10 text-center shadow-soft space-y-4">
          <Heart className="mx-auto h-12 w-12 text-[#FFB86B]" />
          <p className="text-xl font-bold text-[#18323D]">{s.no_reminders}</p>
        </div>
      ) : (
        <div className="space-y-5">
          {activeEvents.map((ev) => (
            <div
              key={ev.id}
              className={`rounded-3xl bg-white p-6 shadow-soft space-y-5 ${
                focusedEventId === ev.id
                  ? "border-4 border-[#FFB86B] ring-4 ring-[#FFB86B]/30"
                  : "border-2 border-[#176B87]/20"
              }`}
            >
              <div>
                <p className="text-sm font-bold uppercase tracking-wider text-[#176B87]">
                  {ev.slot_label} • {ev.scheduled_local_time}
                </p>
                <h2 className="mt-1 text-3xl font-extrabold text-[#18323D]">{ev.medicine_name}</h2>
                <p className="text-xl font-semibold text-[#536E7A]">{ev.dosage}</p>
                {ev.instructions && <p className="mt-2 rounded-2xl bg-[#F5FAFC] p-3.5 text-lg text-[#18323D]">{ev.instructions}</p>}
              </div>

              {ev.audio_available && ev.generated_audio_id ? (
                <div className="space-y-2">
                  <p className="text-sm font-bold text-[#176B87]">{s.listen_voice} (AI-Generated)</p>
                  <AuthAudioPlayer apiPath={`/reminders/audio/${ev.generated_audio_id}/stream`} />
                </div>
              ) : ev.voice_sample_available && ev.voice_sample_id ? (
                <div className="space-y-2 rounded-2xl border-2 border-[#64CCC5] bg-[#DAFFFB]/35 p-4">
                  <p className="text-base font-bold text-[#176B87]">
                    {s.listen_voice} {ev.voice_sample_speaker ? `(${ev.voice_sample_speaker})` : ""}
                  </p>
                  <AuthAudioPlayer apiPath={`/voices/samples/${ev.voice_sample_id}/stream`} />
                  <button
                    type="button"
                    onClick={() => listenText(ev)}
                    className="inline-flex items-center gap-2 text-sm font-bold text-[#176B87] underline"
                  >
                    <Volume2 className="h-4 w-4" /> Read Reminder Aloud
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => listenText(ev)}
                  className="flex w-full items-center justify-center gap-3 rounded-2xl border-2 border-[#176B87] bg-[#DAFFFB]/40 px-5 py-4 text-xl font-bold text-[#176B87] hover:bg-[#DAFFFB]"
                >
                  <Volume2 className="h-7 w-7" /> {s.listen_voice}
                </button>
              )}

              <div className="grid gap-3 pt-1">
                <button
                  disabled={busyId === ev.id}
                  onClick={() => respond(ev, "taken")}
                  className="flex w-full items-center justify-center gap-3 rounded-2xl bg-emerald-600 px-6 py-5 text-xl font-extrabold text-white shadow-md hover:bg-emerald-700 disabled:opacity-60"
                >
                  <CheckCircle2 className="h-7 w-7" /> {s.taken_btn}
                </button>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <button
                    disabled={busyId === ev.id}
                    onClick={() => respond(ev, "not_taken")}
                    className="flex items-center justify-center gap-2 rounded-2xl bg-amber-500 px-5 py-4 text-lg font-extrabold text-white hover:bg-amber-600 disabled:opacity-60"
                  >
                    <XCircle className="h-6 w-6" /> {s.not_taken_btn}
                  </button>
                  <button
                    disabled={busyId === ev.id}
                    onClick={() => respond(ev, "remind_later")}
                    className="flex items-center justify-center gap-2 rounded-2xl border-2 border-[#176B87] bg-white px-5 py-4 text-lg font-extrabold text-[#176B87] hover:bg-[#F5FAFC] disabled:opacity-60"
                  >
                    <Clock className="h-6 w-6" /> {s.later_btn}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <p className="text-center text-xs text-[#536E7A]">{s.reported_note}</p>

      <PatientPwaPanel />

      {celebrationVideo && (
        <MemoryVideoPlayerModal video={celebrationVideo} onClose={() => setCelebrationVideo(null)} />
      )}
    </div>
  );
};
