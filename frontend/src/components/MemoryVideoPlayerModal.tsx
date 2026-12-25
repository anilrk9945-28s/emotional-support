import React, { useEffect, useState, useRef } from "react";
import { X, Volume2, VolumeX, ChevronLeft, ChevronRight, Download, Play, Pause, Sparkles } from "lucide-react";
import type { MemoryVideo } from "../types";
import { apiRequest, fetchAuthenticatedMediaUrl } from "../api/client";
import { AiGeneratedBadge } from "./StatusBadge";
import { speakWithBestVoice } from "../i18n/patientStrings";

interface Props {
  video: MemoryVideo;
  onClose: () => void;
}

const THEME_STYLES: Record<string, { bg: string; c1: string; c2: string; accent: string }> = {
  festive_glow: {
    bg: "from-[#4a1c1c] via-[#7c2d12] to-[#b45309]",
    c1: "#4a1c1c",
    c2: "#b45309",
    accent: "#FCD34D",
  },
  warm_home: {
    bg: "from-[#1e3a4c] via-[#176B87] to-[#2c7a7b]",
    c1: "#1e3a4c",
    c2: "#2c7a7b",
    accent: "#FFB86B",
  },
  nature_serenity: {
    bg: "from-[#0f3d3e] via-[#136f63] to-[#2a9d8f]",
    c1: "#0f3d3e",
    c2: "#2a9d8f",
    accent: "#DAFFFB",
  },
  golden_memory: {
    bg: "from-[#2d2342] via-[#5c3d6e] to-[#b56576]",
    c1: "#2d2342",
    c2: "#b56576",
    accent: "#FDE68A",
  },
  starlight_calm: {
    bg: "from-[#0f2630] via-[#17465c] to-[#176B87]",
    c1: "#0f2630",
    c2: "#176B87",
    accent: "#64CCC5",
  },
};

function wrapCanvasText(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string[] {
  const words = text.split(/\s+/);
  const lines: string[] = [];
  let line = "";
  for (const word of words) {
    const test = line ? `${line} ${word}` : word;
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line);
      line = word;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  return lines;
}

export const MemoryVideoPlayerModal: React.FC<Props> = ({ video, onClose }) => {
  const [mp4Url, setMp4Url] = useState<string | null>(null);
  const [slideIdx, setSlideIdx] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [imageUrls, setImageUrls] = useState<Record<string, string>>({});
  const [speaking, setSpeaking] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadMsg, setDownloadMsg] = useState<string | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    apiRequest(`/memories/videos/${video.id}/played`, { method: "POST" }).catch(() => {});
    return () => {
      mountedRef.current = false;
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, [video.id]);

  useEffect(() => {
    let objUrl: string | null = null;
    if (video.has_video_file) {
      fetchAuthenticatedMediaUrl(`/memories/videos/${video.id}/stream`)
        .then((u) => {
          if (mountedRef.current) {
            objUrl = u;
            setMp4Url(u);
          } else {
            URL.revokeObjectURL(u);
          }
        })
        .catch(() => {});
    }
    return () => {
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [video.id, video.has_video_file]);

  useEffect(() => {
    const urlsToRevoke: string[] = [];
    const memIds = Array.from(new Set((video.subtitles || []).map((s) => s.memory_id).filter(Boolean))) as string[];
    memIds.forEach((mid) => {
      fetchAuthenticatedMediaUrl(`/memories/${mid}/media`)
        .then((u) => {
          if (mountedRef.current) {
            urlsToRevoke.push(u);
            setImageUrls((prev) => ({ ...prev, [mid]: u }));
          } else {
            URL.revokeObjectURL(u);
          }
        })
        .catch(() => {});
    });
    return () => {
      urlsToRevoke.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [video.subtitles]);

  const slides = video.subtitles?.length
    ? video.subtitles
    : [{ index: 0, memory_id: null, text: video.narration_text, start_seconds: 0, duration_seconds: 6, scene_label: "Memory", visual_theme: "warm_home" }];

  useEffect(() => {
    if (video.has_video_file || !playing || slides.length <= 1) return;
    const ms = (slides[slideIdx]?.duration_seconds || 5) * 1000;
    const timer = window.setTimeout(() => setSlideIdx((i) => (i + 1) % slides.length), ms);
    return () => window.clearTimeout(timer);
  }, [video.has_video_file, playing, slideIdx, slides]);

  const toggleNarration = () => {
    if (!("speechSynthesis" in window)) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    const res = speakWithBestVoice(video.narration_text, video.language, 0.9);
    setSpeaking(res.started);
  };

  // Real browser-side Canvas -> WebM video export (no ffmpeg or paid API required!)
  const downloadWebMVideo = async () => {
    if (typeof MediaRecorder === "undefined") {
      setDownloadMsg("Your browser does not support video recording export.");
      return;
    }
    setDownloading(true);
    setDownloadMsg("Rendering video scenes... please wait (~12 seconds).");
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 1280;
      canvas.height = 720;
      const ctx = canvas.getContext("2d")!;

      // Preload any available slide images
      const loadedImgs: Record<string, HTMLImageElement> = {};
      await Promise.all(
        Object.entries(imageUrls).map(
          ([mid, url]) =>
            new Promise<void>((resolve) => {
              const img = new Image();
              img.crossOrigin = "anonymous";
              img.onload = () => {
                loadedImgs[mid] = img;
                resolve();
              };
              img.onerror = () => resolve();
              img.src = url;
            })
        )
      );

      const stream = canvas.captureStream(24);
      const mime = MediaRecorder.isTypeSupported("video/webm;codecs=vp9")
        ? "video/webm;codecs=vp9"
        : "video/webm";
      const recorder = new MediaRecorder(stream, { mimeType: mime });
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };

      const donePromise = new Promise<Blob>((resolve) => {
        recorder.onstop = () => resolve(new Blob(chunks, { type: "video/webm" }));
      });

      recorder.start();

      // Render each scene smoothly (2.5s per scene during export so download is fast & crisp)
      const fps = 24;
      const framesPerScene = 60;
      const particles = Array.from({ length: 28 }, (_, i) => ({
        x: (i * 197) % 1280,
        y: (i * 131) % 720,
        r: 2 + (i % 5) * 1.6,
        sp: 0.4 + (i % 4) * 0.25,
      }));

      for (let sIdx = 0; sIdx < slides.length; sIdx++) {
        const sc = slides[sIdx];
        const palette = THEME_STYLES[sc.visual_theme || "warm_home"] || THEME_STYLES.warm_home;
        const img = sc.memory_id ? loadedImgs[sc.memory_id] : null;

        for (let f = 0; f < framesPerScene; f++) {
          const progress = f / framesPerScene;
          const alpha =
            f < 10 ? f / 10 : f > framesPerScene - 10 ? (framesPerScene - f) / 10 : 1;

          // Background gradient
          const grad = ctx.createLinearGradient(0, 0, 1280, 720);
          grad.addColorStop(0, palette.c1);
          grad.addColorStop(1, palette.c2);
          ctx.fillStyle = grad;
          ctx.fillRect(0, 0, 1280, 720);

          if (img) {
            const scale = 1.0 + progress * 0.06;
            const dw = 1280 * scale;
            const dh = 720 * scale;
            ctx.save();
            ctx.globalAlpha = 0.55;
            ctx.drawImage(img, (1280 - dw) / 2, (720 - dh) / 2, dw, dh);
            ctx.restore();
          }

          // Floating warm bokeh particles
          for (const p of particles) {
            const py = (p.y - (sIdx * framesPerScene + f) * p.sp) % 720;
            const drawY = py < 0 ? py + 720 : py;
            ctx.beginPath();
            ctx.arc(p.x, drawY, p.r, 0, Math.PI * 2);
            ctx.fillStyle = `${palette.accent}55`;
            ctx.fill();
          }

          // Soft dark overlay for crisp subtitle legibility
          const ov = ctx.createLinearGradient(0, 0, 0, 720);
          ov.addColorStop(0, "rgba(0,0,0,0.18)");
          ov.addColorStop(1, "rgba(0,0,0,0.58)");
          ctx.fillStyle = ov;
          ctx.fillRect(0, 0, 1280, 720);

          // Text content
          ctx.save();
          ctx.globalAlpha = alpha;
          ctx.textAlign = "center";

          // Badge
          ctx.fillStyle = palette.accent;
          ctx.font = "bold 22px Inter, sans-serif";
          ctx.fillText(`SCENE ${sIdx + 1} OF ${slides.length}  •  ${(sc.scene_label || "MEMORY").toUpperCase()}`, 640, 150);

          // Main script caption
          ctx.fillStyle = "#ffffff";
          ctx.font = "bold 46px Inter, Noto Sans Kannada, Noto Sans Devanagari, Noto Sans Tamil, Noto Sans Telugu, sans-serif";
          const lines = wrapCanvasText(ctx, sc.text, 1020);
          const startY = 340 - ((lines.length - 1) * 58) / 2;
          lines.forEach((ln, i) => ctx.fillText(ln, 640, startY + i * 62));

          // Watermark
          ctx.fillStyle = "rgba(255,255,255,0.72)";
          ctx.font = "500 20px Inter, sans-serif";
          ctx.fillText("CareBridge AI  •  AI-Generated Family Memory Video", 640, 660);
          ctx.restore();

          await new Promise((r) => setTimeout(r, 1000 / fps));
        }
      }

      recorder.stop();
      const blob = await donePromise;
      const dlUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = dlUrl;
      a.download = `${video.title.replace(/[^a-z0-9]+/gi, "_").toLowerCase()}_carebridge.webm`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(dlUrl);
      setDownloadMsg("Downloaded WebM memory video!");
    } catch (e: any) {
      setDownloadMsg(`Export failed: ${e.message}`);
    } finally {
      setDownloading(false);
    }
  };

  const current = slides[slideIdx];
  const currentImg = current?.memory_id ? imageUrls[current.memory_id] : null;
  const theme = THEME_STYLES[current?.visual_theme || "warm_home"] || THEME_STYLES.warm_home;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/80 p-4 backdrop-blur-sm">
      <div className="relative w-full max-w-3xl overflow-hidden rounded-3xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-lg font-bold text-[#18323D]">{video.title}</h3>
              <AiGeneratedBadge label="AI-Generated Scripted Video" />
            </div>
            <p className="text-xs text-[#536E7A]">{video.disclosure}</p>
          </div>
          <button onClick={onClose} className="rounded-xl p-2 text-slate-500 hover:bg-slate-100" aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className={`relative aspect-video w-full overflow-hidden flex items-center justify-center bg-gradient-to-br ${theme.bg}`}>
          {mp4Url ? (
            <video src={mp4Url} controls autoPlay className="h-full w-full object-contain" />
          ) : (
            <>
              {currentImg && (
                <img
                  src={currentImg}
                  alt={current.text}
                  className="h-full w-full object-cover opacity-50 animate-kenburns absolute inset-0"
                />
              )}
              <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/25 to-black/20" />

              {/* Decorative warm sparkle accents */}
              <div className="pointer-events-none absolute inset-0 overflow-hidden opacity-40">
                <div className="absolute left-[12%] top-[20%] h-3 w-3 rounded-full bg-amber-300 blur-[2px] animate-pulse" />
                <div className="absolute right-[18%] top-[26%] h-4 w-4 rounded-full bg-amber-200 blur-[3px] animate-pulse" />
                <div className="absolute left-[25%] bottom-[22%] h-2.5 w-2.5 rounded-full bg-teal-200 blur-[1px] animate-pulse" />
                <div className="absolute right-[14%] bottom-[30%] h-3 w-3 rounded-full bg-amber-300 blur-[2px] animate-pulse" />
              </div>

              <div className="relative z-10 max-w-2xl px-8 text-center text-white space-y-3 animate-fadeIn" key={slideIdx}>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-bold uppercase tracking-widest text-amber-200 backdrop-blur">
                  <Sparkles className="h-3 w-3" /> Scene {slideIdx + 1} of {slides.length}
                  {current.scene_label ? ` • ${current.scene_label}` : ""}
                </span>
                <p className="text-2xl sm:text-3xl font-bold leading-snug drop-shadow-md">
                  {current.text}
                </p>
              </div>

              {slides.length > 1 && (
                <>
                  <button
                    onClick={() => setSlideIdx((i) => (i - 1 + slides.length) % slides.length)}
                    className="absolute left-3 top-1/2 z-20 -translate-y-1/2 rounded-full bg-black/40 p-2 text-white hover:bg-black/60"
                  >
                    <ChevronLeft className="h-5 w-5" />
                  </button>
                  <button
                    onClick={() => setSlideIdx((i) => (i + 1) % slides.length)}
                    className="absolute right-3 top-1/2 z-20 -translate-y-1/2 rounded-full bg-black/40 p-2 text-white hover:bg-black/60"
                  >
                    <ChevronRight className="h-5 w-5" />
                  </button>
                  {/* Scene progress dots */}
                  <div className="absolute bottom-4 left-0 right-0 z-20 flex items-center justify-center gap-2">
                    {slides.map((_, i) => (
                      <button
                        key={i}
                        onClick={() => setSlideIdx(i)}
                        className={`h-2 rounded-full transition-all ${i === slideIdx ? "w-8 bg-amber-300" : "w-2 bg-white/50"}`}
                        aria-label={`Go to scene ${i + 1}`}
                      />
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </div>

        {/* Script controls */}
        <div className="flex flex-wrap items-center justify-between gap-3 bg-[#F5FAFC] px-5 py-4">
          <div className="flex flex-wrap items-center gap-2">
            {!mp4Url && (
              <button onClick={() => setPlaying((p) => !p)} className="cb-btn-secondary py-2 px-3 text-xs">
                {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                {playing ? "Pause" : "Play"}
              </button>
            )}
            <button onClick={toggleNarration} className="cb-btn-primary py-2 px-3.5 text-xs">
              {speaking ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
              {speaking ? "Stop Narration" : "Narrate Script"}
            </button>
            {!mp4Url && (
              <button onClick={downloadWebMVideo} disabled={downloading} className="cb-btn-secondary py-2 px-3.5 text-xs">
                <Download className="h-3.5 w-3.5" />
                {downloading ? "Rendering Video..." : "Download Video (.webm)"}
              </button>
            )}
          </div>
          {downloadMsg && <p className="text-xs font-medium text-[#176B87]">{downloadMsg}</p>}
        </div>

        {/* Full scene-by-scene script drawer */}
        <div className="max-h-40 overflow-y-auto border-t border-slate-100 bg-white px-5 py-3 space-y-1.5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#176B87]">Full Video Script ({slides.length} scenes)</p>
          {slides.map((sc, i) => (
            <button
              key={i}
              onClick={() => setSlideIdx(i)}
              className={`block w-full rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                i === slideIdx ? "bg-[#DAFFFB]/70 font-semibold text-[#18323D]" : "text-[#536E7A] hover:bg-slate-50"
              }`}
            >
              <strong>{i + 1}. {sc.scene_label || "Scene"}:</strong> {sc.text}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
