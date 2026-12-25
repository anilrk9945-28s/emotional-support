import React, { useRef, useState } from "react";
import { Mic, Square, Upload, Trash2 } from "lucide-react";

interface Props {
  onAudioReady: (file: File, durationSeconds: number | null) => void;
}

export const VoiceRecorder: React.FC<Props> = ({ onAudioReady }) => {
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const startRecording = async () => {
    setError(null);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setError("Microphone recording is not supported in this browser. Please upload an audio file instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = () => {
        const mime = mr.mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: mime });
        const ext = mime.includes("ogg") ? "ogg" : mime.includes("mp4") ? "m4a" : "webm";
        const file = new File([blob], `family_voice_${Date.now()}.${ext}`, { type: mime });
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        setPreviewUrl(URL.createObjectURL(blob));
        onAudioReady(file, seconds);
        stream.getTracks().forEach((t) => t.stop());
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setSeconds(0);
      setRecording(true);
      timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      setError("Could not access microphone. Please allow microphone permission or upload an audio file.");
    }
  };

  const stopRecording = () => {
    if (timerRef.current) window.clearInterval(timerRef.current);
    mediaRecorderRef.current?.stop();
    setRecording(false);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(URL.createObjectURL(file));
    onAudioReady(file, null);
  };

  const clearPreview = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setSeconds(0);
  };

  return (
    <div className="space-y-3 rounded-2xl border border-dashed border-[#176B87]/30 bg-[#F5FAFC] p-4">
      <div className="flex flex-wrap items-center gap-3">
        {!recording ? (
          <button type="button" onClick={startRecording} className="cb-btn-primary">
            <Mic className="h-4 w-4" /> Record with Microphone
          </button>
        ) : (
          <button type="button" onClick={stopRecording} className="cb-btn-danger">
            <Square className="h-4 w-4" /> Stop ({seconds}s)
          </button>
        )}

        <label className="cb-btn-secondary cursor-pointer">
          <Upload className="h-4 w-4" /> Upload Audio File
          <input
            type="file"
            accept=".mp3,.wav,.m4a,.ogg,.webm,.aac,.flac,audio/*"
            onChange={handleFileChange}
            className="hidden"
          />
        </label>
        <span className="text-xs text-[#536E7A]">MP3, WAV, M4A, OGG, WebM (max 20 MB; 15–60s recommended)</span>
      </div>

      {error && <p className="text-xs font-medium text-rose-600">{error}</p>}

      {previewUrl && (
        <div className="flex items-center gap-3 rounded-xl bg-white p-3 shadow-sm">
          <audio controls src={previewUrl} className="w-full" />
          <button
            type="button"
            onClick={clearPreview}
            className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
            title="Clear recording"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
};
