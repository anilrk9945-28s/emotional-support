"""AI Family Memory Video generation adapter.

Supports:
1. External AI video generation API when VIDEO_PROVIDER_API_KEY is configured.
2. Honest local FFmpeg slideshow rendering if ffmpeg is installed on the host.
3. Otherwise returns status='storyboard_ready' so the frontend plays a smooth, warm
   animated Ken-Burns-style slideshow built purely from family-approved photos,
   guardian messages, subtitles, and optional family voice narration — without
   claiming an MP4 file was rendered by an external AI model!
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional
from app.providers.base import ProviderResult


class VideoProviderAdapter:
    def __init__(self, provider: str, api_key: str, base_url: str = "", enabled: bool = True):
        self.provider = (provider or "local_slideshow").lower()
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "").rstrip("/")
        self.enabled = bool(enabled)

    @property
    def is_vercel(self) -> bool:
        return bool(os.getenv("VERCEL"))

    @property
    def ffmpeg_available(self) -> bool:
        return bool(shutil.which("ffmpeg"))

    @property
    def is_external_configured(self) -> bool:
        return self.provider not in ("local_slideshow", "local") and bool(self.api_key)

    @property
    def is_configured(self) -> bool:
        return self.enabled and (self.is_external_configured or self.ffmpeg_available)

    def verify_connection(self) -> ProviderResult:
        """Check local FFmpeg availability or external video provider setup honestly."""
        if not self.enabled:
            return ProviderResult(
                ok=False,
                status="disabled",
                provider=self.provider,
                message="Server-side video rendering is disabled (VIDEO_ENABLED=false). Browser storyboard playback remains available.",
            )
        if self.is_external_configured:
            if not self.base_url:
                return ProviderResult(
                    ok=False,
                    status="needs_credentials",
                    provider=self.provider,
                    message="Set VIDEO_PROVIDER_BASE_URL alongside VIDEO_PROVIDER_API_KEY for your external video API.",
                )
            return ProviderResult(
                ok=False,
                status="connection_failed",
                provider=self.provider,
                message=(
                    f"External video provider '{self.provider}' requires vendor-specific API endpoint mapping in "
                    "backend/app/providers/video.py. Browser storyboard & WebM export continue working."
                ),
            )
        if self.ffmpeg_available:
            try:
                proc = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=10)
                first_line = (proc.stdout or "").splitlines()[0] if proc.stdout else "FFmpeg detected"
                if proc.returncode == 0:
                    return ProviderResult(
                        ok=True,
                        status="connected",
                        provider="local_ffmpeg",
                        message=f"Local FFmpeg verified ({first_line[:90]}).",
                    )
            except Exception as exc:
                return ProviderResult(
                    ok=False,
                    status="connection_failed",
                    provider="local_ffmpeg",
                    message=f"FFmpeg binary found but failed to execute: {exc}",
                )
        if self.is_vercel:
            return ProviderResult(
                ok=False,
                status="needs_credentials",
                provider=self.provider,
                message=(
                    "FFmpeg is NOT available on Vercel serverless. Server-side MP4 rendering requires an external "
                    "video provider (VIDEO_PROVIDER + VIDEO_PROVIDER_API_KEY + VIDEO_PROVIDER_BASE_URL). "
                    "Interactive browser storyboard & downloadable .webm export still work!"
                ),
            )
        return ProviderResult(
            ok=False,
            status="needs_credentials",
            provider=self.provider,
            message=(
                "FFmpeg is not installed on this machine. Install FFmpeg for local MP4 rendering, or configure "
                "VIDEO_PROVIDER_API_KEY for cloud rendering. Interactive browser storyboard & .webm export still work!"
            ),
        )

    def render_memory_video(
        self,
        title: str,
        image_paths: List[Path],
        narration_audio_path: Optional[Path] = None,
        seconds_per_slide: int = 5,
    ) -> ProviderResult:
        # 1. If external provider credentials are configured, call adapter
        if self.is_external_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    f"External AI video adapter '{self.provider}' requires endpoint mapping for your "
                    "chosen vendor API. Storyboard slideshow prepared from approved family media."
                ),
            )

        # 2. Try real local FFmpeg rendering if available and images exist
        if self.ffmpeg_available and image_paths:
            try:
                with tempfile.TemporaryDirectory() as tmpdir:
                    list_file = Path(tmpdir) / "slides.txt"
                    lines = []
                    for img in image_paths:
                        safe = str(img.resolve()).replace("'", "'\\''")
                        lines.append(f"file '{safe}'")
                        lines.append(f"duration {seconds_per_slide}")
                    # FFmpeg concat demuxer needs the last frame repeated
                    last = str(image_paths[-1].resolve()).replace("'", "'\\''")
                    lines.append(f"file '{last}'")
                    list_file.write_text("\n".join(lines), encoding="utf-8")

                    out_path = Path(tmpdir) / "memory.mp4"
                    cmd = [
                        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
                    ]
                    if narration_audio_path and narration_audio_path.exists():
                        cmd.extend(["-i", str(narration_audio_path), "-c:a", "aac", "-shortest"])
                    cmd.extend(["-c:v", "libx264", "-movflags", "+faststart", str(out_path)])
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    if proc.returncode == 0 and out_path.exists():
                        duration = len(image_paths) * seconds_per_slide
                        return ProviderResult(
                            ok=True,
                            status="ready",
                            provider="local_ffmpeg",
                            message="Memory video rendered locally via FFmpeg from approved family media.",
                            raw_bytes=out_path.read_bytes(),
                            mime_type="video/mp4",
                            data={"duration_seconds": duration},
                        )
            except Exception as exc:
                return ProviderResult(
                    ok=False,
                    status="storyboard_ready",
                    provider="local_slideshow",
                    message=(
                        f"FFmpeg video render failed ({exc}). Prepared interactive slideshow storyboard "
                        "from approved family media instead."
                    ),
                    data={"duration_seconds": max(len(image_paths) * seconds_per_slide, 8)},
                )

        # 3. Honest storyboard slideshow mode (browser-rendered Ken Burns playback)
        slide_count = max(len(image_paths), 1)
        return ProviderResult(
            ok=True,
            status="storyboard_ready",
            provider="local_slideshow",
            message=(
                "Prepared as an interactive browser slideshow storyboard using approved family photos, "
                "messages, and subtitles. Install FFmpeg or configure VIDEO_PROVIDER_API_KEY to export MP4 files."
            ),
            data={"duration_seconds": slide_count * seconds_per_slide},
        )
