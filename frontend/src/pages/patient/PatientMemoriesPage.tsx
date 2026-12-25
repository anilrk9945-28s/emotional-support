import React, { useEffect, useState } from "react";
import { Play, Heart } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getPatientStrings } from "../../i18n/patientStrings";
import { AuthImage } from "../../components/AuthMedia";
import { MemoryVideoPlayerModal } from "../../components/MemoryVideoPlayerModal";
import { AiGeneratedBadge } from "../../components/StatusBadge";
import { LoadingSpinner } from "../../components/LoadingSpinner";
import type { Patient, FamilyMemory, MemoryVideo } from "../../types";

export const PatientMemoriesPage: React.FC = () => {
  const { profile } = useAuth();
  const s = getPatientStrings((profile as Patient | null)?.preferred_language);
  const [memories, setMemories] = useState<FamilyMemory[]>([]);
  const [videos, setVideos] = useState<MemoryVideo[]>([]);
  const [playing, setPlaying] = useState<MemoryVideo | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiRequest<{ memories: FamilyMemory[] }>("/memories"),
      apiRequest<{ videos: MemoryVideo[] }>("/memories/videos"),
    ])
      .then(([m, v]) => {
        setMemories(m.memories);
        setVideos(v.videos);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-extrabold text-[#18323D] flex items-center gap-2">
        <Heart className="h-8 w-8 text-[#FFB86B]" /> {s.memories}
      </h1>

      {videos.length > 0 && (
        <div className="space-y-3">
          {videos.map((v) => (
            <div key={v.id} className="rounded-3xl bg-white p-5 shadow-soft border-2 border-[#64CCC5]/40 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-xl font-bold text-[#18323D]">{v.title}</h2>
                <AiGeneratedBadge />
              </div>
              <p className="text-base text-[#536E7A]">{v.narration_text}</p>
              <button
                onClick={() => setPlaying(v)}
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-[#176B87] px-5 py-4 text-lg font-bold text-white hover:bg-[#115066]"
              >
                <Play className="h-6 w-6" /> {s.play_memory}
              </button>
            </div>
          ))}
        </div>
      )}

      {memories.length === 0 && videos.length === 0 ? (
        <div className="rounded-3xl bg-white p-10 text-center text-lg text-[#536E7A]">
          Your family has not uploaded memories yet.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {memories.map((m) => (
            <div key={m.id} className="overflow-hidden rounded-3xl bg-white shadow-soft">
              {m.has_media && m.media_type === "image" && (
                <AuthImage apiPath={`/memories/${m.id}/media`} alt={m.title} className="h-56 w-full object-cover" />
              )}
              <div className="p-5">
                <h3 className="text-xl font-bold text-[#18323D]">{m.title}</h3>
                {m.emotional_message && <p className="mt-1 text-base text-[#536E7A]">{m.emotional_message}</p>}
              </div>
            </div>
          ))}
        </div>
      )}

      {playing && <MemoryVideoPlayerModal video={playing} onClose={() => setPlaying(null)} />}
    </div>
  );
};
