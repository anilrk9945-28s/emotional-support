import React, { useEffect, useState } from "react";
import { Upload, Film, Play, Trash2, Heart, ShieldCheck, Sparkles } from "lucide-react";
import { apiRequest } from "../../api/client";
import { AuthImage } from "../../components/AuthMedia";
import { StatusBadge, AiGeneratedBadge } from "../../components/StatusBadge";
import { MemoryVideoPlayerModal } from "../../components/MemoryVideoPlayerModal";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import { LANGUAGES_META } from "../../i18n/patientStrings";
import type { Patient, FamilyMemory, MemoryVideo } from "../../types";

export const FamilyMemoriesPage: React.FC = () => {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [selectedPatient, setSelectedPatient] = useState("");
  const [memories, setMemories] = useState<FamilyMemory[]>([]);
  const [videos, setVideos] = useState<MemoryVideo[]>([]);
  const [loading, setLoading] = useState(true);
  const [playingVideo, setPlayingVideo] = useState<MemoryVideo | null>(null);

  // 2-line scripted video generator state
  const [momentLine1, setMomentLine1] = useState("");
  const [momentLine2, setMomentLine2] = useState("");
  const [scriptLang, setScriptLang] = useState("en");
  const [scriptTone, setScriptTone] = useState("loving");
  const [generatingScript, setGeneratingScript] = useState(false);

  // Gallery memory upload state
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("family_photo");
  const [description, setDescription] = useState("");
  const [emotionalMsg, setEmotionalMsg] = useState("");
  const [language, setLanguage] = useState("en");
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [uploading, setUploading] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async (pid?: string) => {
    try {
      const pRes = await apiRequest<{ patients: Patient[] }>("/patients");
      setPatients(pRes.patients);
      const activePid = pid || selectedPatient || pRes.patients[0]?.id || "";
      setSelectedPatient(activePid);
      if (activePid) {
        const pt = pRes.patients.find((p) => p.id === activePid);
        if (pt && !pid) {
          setScriptLang(pt.preferred_language || "en");
          setLanguage(pt.preferred_language || "en");
        }
        const [mRes, vRes] = await Promise.all([
          apiRequest<{ memories: FamilyMemory[] }>(`/memories?patient_id=${activePid}`),
          apiRequest<{ videos: MemoryVideo[] }>(`/memories/videos?patient_id=${activePid}`),
        ]);
        setMemories(mRes.memories);
        setVideos(vRes.videos);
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

  const generateScriptedVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    if (!momentLine1.trim()) return setError("Please write Line 1 describing your special moment.");
    setGeneratingScript(true);
    try {
      const res = await apiRequest<{ video: MemoryVideo }>("/memories/videos/generate-scripted", {
        method: "POST",
        body: JSON.stringify({
          patient_id: selectedPatient,
          line1: momentLine1.trim(),
          line2: momentLine2.trim(),
          language: scriptLang,
          emotional_tone: scriptTone,
        }),
      });
      setMomentLine1("");
      setMomentLine2("");
      setMsg("Your 5-scene scripted memory video is ready! Opening player now — you can also download it as .webm.");
      await load(selectedPatient);
      setPlayingVideo(res.video);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setGeneratingScript(false);
    }
  };

  const quickUseMemory = (mem: FamilyMemory) => {
    setMomentLine1(mem.title);
    setMomentLine2(mem.emotional_message || mem.description || "");
    setScriptLang(mem.language || scriptLang);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const uploadMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    if (!consent) return setError("Please confirm authorization for this private family memory.");
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("patient_id", selectedPatient);
      fd.append("title", title);
      fd.append("category", category);
      fd.append("description", description);
      fd.append("emotional_message", emotionalMsg);
      fd.append("language", language);
      fd.append("consent_confirmed", "true");
      fd.append("approved_for_video", "true");
      if (file) fd.append("media", file);

      await apiRequest("/memories", { method: "POST", body: fd });
      setTitle("");
      setDescription("");
      setEmotionalMsg("");
      setFile(null);
      setConsent(false);
      setMsg("Family memory saved privately and approved for scripted videos.");
      await load(selectedPatient);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const deleteMemory = async (id: string) => {
    if (!window.confirm("Permanently delete this memory and its private file?")) return;
    await apiRequest(`/memories/${id}`, { method: "DELETE" });
    await load(selectedPatient);
  };

  const deleteVideo = async (id: string) => {
    if (!window.confirm("Delete this scripted memory video?")) return;
    await apiRequest(`/memories/videos/${id}`, { method: "DELETE" });
    await load(selectedPatient);
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#18323D]">Family Memories &amp; Scripted Video Studio</h1>
          <p className="text-sm text-[#536E7A]">
            Tell us a special family moment in 2 lines—we turn your exact words into a warm, downloadable scripted memory video.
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
              if (pt) setScriptLang(pt.preferred_language || "en");
              load(pid);
            }}
          >
            {patients.map((p) => (
              <option key={p.id} value={p.id}>{p.full_name}</option>
            ))}
          </select>
        )}
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</div>}

      {/* HERO FEATURE: 2-Line Moment -> Scripted Video Generator */}
      <form
        onSubmit={generateScriptedVideo}
        className="rounded-3xl bg-gradient-to-br from-[#176B87] via-[#155F78] to-[#0F4356] p-6 sm:p-7 text-white shadow-soft space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-[11px] font-bold text-[#DAFFFB]">
              <Sparkles className="h-3 w-3 text-[#FFB86B]" /> 2-Line Moment → Scripted Memory Video
            </span>
            <h2 className="mt-2 text-xl sm:text-2xl font-bold">Tell me any moment in 2 lines</h2>
            <p className="text-xs sm:text-sm text-white/80">
              Example: “Decorating the home on Diwali with my family” — we build a 5-scene scripted video strictly from your words (never fabricated!).
            </p>
          </div>
        </div>

        <div className="grid gap-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#DAFFFB]">Line 1: What happened? *</label>
            <input
              required
              className="w-full rounded-xl border border-white/25 bg-white px-4 py-3 text-sm text-[#18323D] outline-none focus:ring-2 focus:ring-[#FFB86B]"
              value={momentLine1}
              onChange={(e) => setMomentLine1(e.target.value)}
              placeholder="e.g., Decorating the home on Diwali with my family"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#DAFFFB]">Line 2: How did it feel / special detail?</label>
            <input
              className="w-full rounded-xl border border-white/25 bg-white px-4 py-3 text-sm text-[#18323D] outline-none focus:ring-2 focus:ring-[#FFB86B]"
              value={momentLine2}
              onChange={(e) => setMomentLine2(e.target.value)}
              placeholder="e.g., Maa smiled so brightly while we lit diyas and shared sweets together"
            />
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#DAFFFB]">Video Language</label>
            <select
              className="w-full rounded-xl border border-white/25 bg-white px-3 py-2.5 text-sm text-[#18323D]"
              value={scriptLang}
              onChange={(e) => setScriptLang(e.target.value)}
            >
              {LANGUAGES_META.map((l) => (
                <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#DAFFFB]">Emotional Mood</label>
            <select
              className="w-full rounded-xl border border-white/25 bg-white px-3 py-2.5 text-sm text-[#18323D]"
              value={scriptTone}
              onChange={(e) => setScriptTone(e.target.value)}
            >
              <option value="loving">Loving</option>
              <option value="nostalgic">Nostalgic</option>
              <option value="joyful">Joyful</option>
              <option value="grateful">Grateful</option>
              <option value="caring">Caring</option>
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={generatingScript || !selectedPatient}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#FFB86B] px-5 py-2.5 text-sm font-extrabold text-[#18323D] shadow-md transition hover:bg-[#ffaa4c] disabled:opacity-60"
            >
              <Film className="h-4 w-4" />
              {generatingScript ? "Creating Scripted Video..." : "Make Scripted Video"}
            </button>
          </div>
        </div>
      </form>

      {/* Prepared Scripted Videos Library */}
      <section className="glass-card rounded-3xl p-6 shadow-sm space-y-4">
        <div>
          <h2 className="text-base font-bold text-[#18323D] flex items-center gap-2">
            <Film className="h-4 w-4 text-[#176B87]" /> Your Scripted Memory Videos ({videos.length})
          </h2>
          <p className="text-xs text-[#536E7A]">Click Play to watch the animated scenes, narrate the script, or download as a real .webm video file.</p>
        </div>

        {videos.length === 0 ? (
          <p className="rounded-xl bg-[#F5FAFC] p-6 text-center text-sm text-[#536E7A]">
            Write a 2-line moment above to create your first scripted memory video!
          </p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {videos.map((v) => (
              <div key={v.id} className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold text-[#18323D]">{v.title}</h3>
                      <AiGeneratedBadge label="Scripted Video" />
                    </div>
                    <p className="mt-1 text-xs text-[#536E7A] line-clamp-2">{v.narration_text}</p>
                  </div>
                  <StatusBadge status={v.status} />
                </div>
                <p className="text-[11px] text-[#536E7A]">
                  {v.subtitles?.length || 1} scenes • Played {v.play_count} times • Language: {v.language.toUpperCase()}
                </p>
                <div className="flex items-center gap-2 pt-1">
                  <button onClick={() => setPlayingVideo(v)} className="cb-btn-primary py-1.5 px-3 text-xs">
                    <Play className="h-3.5 w-3.5" /> Play &amp; Download Video
                  </button>
                  <button onClick={() => deleteVideo(v.id)} className="ml-auto rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Gallery Upload */}
      <form onSubmit={uploadMemory} className="glass-card rounded-3xl p-6 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-[#18323D] flex items-center gap-2">
          <Heart className="h-4 w-4 text-[#FFB86B]" /> Add Photos / Memories to Gallery
        </h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold">Memory Title *</label>
            <input required className="cb-input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g., Diwali 2024 Family Dinner" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Category</label>
            <select className="cb-input" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="family_photo">Family Photograph</option>
              <option value="childhood">Childhood Memory</option>
              <option value="celebration">Celebration / Festival</option>
              <option value="old_video">Family Video</option>
              <option value="message">Heartfelt Message</option>
              <option value="special_occasion">Special Occasion</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-semibold">Warm Message / Subtitle for Patient</label>
            <input className="cb-input" value={emotionalMsg} onChange={(e) => setEmotionalMsg(e.target.value)} placeholder="Remember this happy evening together? We love you!" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Description</label>
            <input className="cb-input" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Context about this memory" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Language</label>
            <select className="cb-input" value={language} onChange={(e) => setLanguage(e.target.value)}>
              {LANGUAGES_META.map((l) => (
                <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>
              ))}
            </select>
          </div>
        </div>

        <label className="cb-btn-secondary cursor-pointer w-fit">
          <Upload className="h-4 w-4" /> {file ? file.name : "Upload Photo or Video (Optional)"}
          <input type="file" accept="image/*,video/*" onChange={(e) => setFile(e.target.files?.[0] || null)} className="hidden" />
        </label>

        <label className="flex items-start gap-2.5 rounded-xl bg-[#F5FAFC] p-3 text-xs text-[#536E7A] cursor-pointer">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 h-4 w-4 text-[#176B87]" />
          <span>
            <strong className="inline-flex items-center gap-1 text-[#18323D]"><ShieldCheck className="h-3.5 w-3.5 text-[#176B87]" /> Family Consent:</strong>{" "}
            I confirm this photograph/video/message is family-approved and authentic.
          </span>
        </label>

        <button type="submit" disabled={uploading || !selectedPatient} className="cb-btn-primary">
          {uploading ? "Uploading..." : "Save Family Memory"}
        </button>
      </form>

      {/* Gallery */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-[#18323D]">Family Memory Gallery ({memories.length})</h2>
        {memories.length === 0 ? (
          <div className="glass-card rounded-2xl p-8 text-center text-sm text-[#536E7A]">No memories uploaded yet.</div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {memories.map((m) => (
              <div key={m.id} className="glass-card overflow-hidden rounded-2xl shadow-sm flex flex-col">
                {m.has_media && m.media_type === "image" ? (
                  <AuthImage apiPath={`/memories/${m.id}/media`} alt={m.title} className="h-44 w-full object-cover" />
                ) : (
                  <div className="flex h-32 items-center justify-center bg-gradient-to-br from-[#176B87]/15 to-[#64CCC5]/30 p-4 text-center text-xs font-medium text-[#176B87]">
                    {m.emotional_message || m.title}
                  </div>
                )}
                <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-[#176B87]">{m.category.replace(/_/g, " ")}</p>
                    <h3 className="text-sm font-bold text-[#18323D] mt-0.5">{m.title}</h3>
                    {m.emotional_message && <p className="mt-1 text-xs text-[#536E7A]">{m.emotional_message}</p>}
                  </div>
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-100">
                    <button
                      onClick={() => quickUseMemory(m)}
                      className="text-xs font-semibold text-[#176B87] hover:underline inline-flex items-center gap-1"
                    >
                      <Sparkles className="h-3 w-3" /> Make Video
                    </button>
                    <button onClick={() => deleteMemory(m.id)} className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {playingVideo && <MemoryVideoPlayerModal video={playingVideo} onClose={() => setPlayingVideo(null)} />}
    </div>
  );
};
