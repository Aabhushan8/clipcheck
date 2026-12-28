"""ffprobe wrapper: extract video metadata and run rule checks against a campaign profile.

Every public function returns plain data structures. The ffprobe binary is a
system dependency; this module auto-detects it and raises DependencyError with a
per-OS install hint when it is missing.
"""
from __future__ import annotations

import json
import logging
import math
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional

log = logging.getLogger("clipcheck.video")

FFMPEG_INSTALL_HINT = (
    "ffmpeg/ffprobe is required but was not found on your PATH.\n"
    "Install it first, then re-run ClipCheck:\n"
    "  Ubuntu/Debian:  sudo apt update && sudo apt install -y ffmpeg\n"
    "  macOS (brew):   brew install ffmpeg\n"
    "  Windows (winget): winget install --id Gyan.FFmpeg -e\n"
    "  Or download a static build: https://www.gyan.dev/ffmpeg/builds/ "
    "(win) / https://johnvansickle.com/ffmpeg/ (linux)"
)


class DependencyError(RuntimeError):
    """Raised when the ffmpeg/ffprobe system dependency is missing."""


class ProbeError(RuntimeError):
    """Raised when a file cannot be probed as a video."""


def ffmpeg_binaries_present() -> bool:
    """True only if both ffmpeg and ffprobe are on PATH."""
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def require_ffmpeg() -> None:
    if not ffmpeg_binaries_present():
        raise DependencyError(FFMPEG_INSTALL_HINT)


@dataclass
class VideoMeta:
    """Normalized metadata from ffprobe."""
    duration_s: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_audio: bool = False
    container: str = ""
    video_codec: str = ""
    audio_codec: str = ""
    size_bytes: int = 0
    size_mb: float = 0.0

    @property
    def aspect_label(self) -> str:
        if not self.width or not self.height:
            return "unknown"
        try:
            ratio = Fraction(self.width, self.height).limit_denominator(16)
            return f"{ratio.numerator}:{ratio.denominator}"
        except (ValueError, ZeroDivisionError):
            return "unknown"


@dataclass
class CheckOutcome:
    name: str
    passed: bool
    detail: str
    fix: str = ""  # human-readable suggestion, set when failed


def probe(path: str) -> VideoMeta:
    """Run ffprobe and return normalized metadata. Raises ProbeError on bad input."""
    require_ffmpeg()
    if not os.path.isfile(path):
        raise ProbeError(f"File not found: {path}")
    if not os.access(path, os.R_OK):
        raise ProbeError(f"File is not readable: {path}")

    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size,format_name",
        "-show_entries", "stream=index,codec_type,codec_name,width,height",
        "-of", "json", path,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ProbeError(f"Timed out probing file: {path}") from exc
    if proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        raise ProbeError(f"Not a readable video file: {path}" + (f" (ffprobe: {stderr})" if stderr else ""))

    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise ProbeError(f"Could not parse ffprobe output for: {path}") from exc

    fmt = data.get("format", {}) or {}
    streams = data.get("streams", []) or []
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video_stream is None:
        raise ProbeError(f"No video stream found in: {path}")
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    # ffprobe lists format aliases like "mov,mp4,m4a,3gp,3g2,mj2" — canonicalize
    # so an .mp4 file is reported as "mp4", not "mov".
    format_names = (fmt.get("format_name") or "").split(",")
    container = "mp4" if "mp4" in format_names else (format_names[0].lower() if format_names[0] else "")

    try:
        duration = float(fmt.get("duration")) if fmt.get("duration") is not None else None
    except (TypeError, ValueError):
        duration = None
    try:
        size_bytes = int(float(fmt.get("size", 0) or 0))
    except (TypeError, ValueError):
        size_bytes = 0
    if size_bytes == 0:
        try:
            size_bytes = os.path.getsize(path)
        except OSError:
            size_bytes = 0

    return VideoMeta(
        duration_s=duration,
        width=video_stream.get("width"),
        height=video_stream.get("height"),
        has_audio=audio_stream is not None,
        container=container,
        video_codec=(video_stream.get("codec_name") or "").lower(),
        audio_codec=((audio_stream or {}).get("codec_name") or "").lower(),
        size_bytes=size_bytes,
        size_mb=round(size_bytes / (1024 * 1024), 2),
    )


def _aspect_ok(meta: VideoMeta, wanted: str) -> bool:
    """Compare like '9:16' against actual resolution, with tolerance for odd heights."""
    try:
        wn, wd = (int(x) for x in wanted.split(":"))
    except ValueError:
        return False
    if wn <= 0 or wd <= 0:  # e.g. "9:0" from an unvalidated profile
        return False
    if not meta.width or not meta.height:
        return False
    return abs((meta.width / meta.height) - (wn / wd)) < 0.02


def run_checks(meta: VideoMeta, rules: Dict[str, Any]) -> List[CheckOutcome]:
    """Run all configured video rule checks. `rules` is the `video:` section of a campaign profile."""
    outcomes: List[CheckOutcome] = []
    dur = rules.get("duration") or {}

    # --- duration min ---
    if dur.get("min") is not None:
        if meta.duration_s is None:
            outcomes.append(CheckOutcome("duration_min", False,
                "Could not determine clip duration.",
                "Re-export the clip so duration metadata is present."))
        elif meta.duration_s < float(dur["min"]) - 0.5:
            outcomes.append(CheckOutcome("duration_min", False,
                f"Clip is {meta.duration_s:.1f}s — campaign needs at least {dur['min']}s.",
                f"Make your clip at least {dur['min']}s long (current: {meta.duration_s:.1f}s)."))
        else:
            outcomes.append(CheckOutcome("duration_min", True,
                f"Duration {meta.duration_s:.1f}s ≥ minimum {dur['min']}s."))

    # --- duration max ---
    if dur.get("max") is not None:
        if meta.duration_s is None:
            outcomes.append(CheckOutcome("duration_max", False,
                "Could not determine clip duration.",
                "Re-export the clip so duration metadata is present."))
        elif meta.duration_s > float(dur["max"]) + 0.5:
            outcomes.append(CheckOutcome("duration_max", False,
                f"Clip is {meta.duration_s:.1f}s — campaign allows at most {dur['max']}s.",
                f"Trim your clip to {dur['max']}s or less (current: {meta.duration_s:.1f}s)."))
        else:
            outcomes.append(CheckOutcome("duration_max", True,
                f"Duration {meta.duration_s:.1f}s ≤ maximum {dur['max']}s."))

    # --- aspect ratio ---
    if rules.get("aspect_ratio"):
        wanted = str(rules["aspect_ratio"])
        if _aspect_ok(meta, wanted):
            outcomes.append(CheckOutcome("aspect_ratio", True,
                f"Aspect ratio {meta.aspect_label} matches required {wanted}."))
        else:
            outcomes.append(CheckOutcome("aspect_ratio", False,
                f"Aspect ratio is {meta.aspect_label} ({meta.width}×{meta.height}) — campaign needs {wanted}.",
                f"Re-export the clip in vertical {wanted} format (current: {meta.width}×{meta.height})."))

    # --- min resolution ---
    min_w, min_h = rules.get("min_width"), rules.get("min_height")
    if min_w is not None or min_h is not None:
        ok = True
        parts = []
        if min_w is not None and (meta.width or 0) < int(min_w):
            ok = False
            parts.append(f"width {meta.width}px < {min_w}px")
        if min_h is not None and (meta.height or 0) < int(min_h):
            ok = False
            parts.append(f"height {meta.height}px < {min_h}px")
        if ok:
            outcomes.append(CheckOutcome("min_resolution", True,
                f"Resolution {meta.width}×{meta.height} meets the minimum."))
        else:
            outcomes.append(CheckOutcome("min_resolution", False,
                f"Resolution {meta.width}×{meta.height} is too small: {', '.join(parts)}.",
                f"Export at a higher resolution (at least {min_w or '?'}×{min_h or '?'})."))

    # --- max file size ---
    if rules.get("max_size_mb") is not None:
        cap = float(rules["max_size_mb"])
        if meta.size_mb <= cap:
            outcomes.append(CheckOutcome("max_size", True,
                f"File size {meta.size_mb} MB ≤ {cap} MB."))
        else:
            outcomes.append(CheckOutcome("max_size", False,
                f"File is {meta.size_mb} MB — campaign limit is {cap} MB.",
                f"Shrink the file below {cap} MB: lower the bitrate or shorten the clip."))

    # --- audio required ---
    if rules.get("require_audio"):
        if meta.has_audio:
            outcomes.append(CheckOutcome("require_audio", True, "Audio stream present."))
        else:
            outcomes.append(CheckOutcome("require_audio", False,
                "No audio stream detected — campaign requires audio.",
                "Re-export with the audio track included (don't mute/strip audio)."))

    # --- container allowlist ---
    allowed = rules.get("allowed_containers") or []
    if allowed:
        allowed_norm = [str(c).lower() for c in allowed]
        if meta.container in allowed_norm:
            outcomes.append(CheckOutcome("container", True,
                f"Container '{meta.container}' is allowed."))
        else:
            outcomes.append(CheckOutcome("container", False,
                f"Container '{meta.container}' is not allowed (allowed: {', '.join(allowed_norm)}).",
                f"Re-export as one of: {', '.join(allowed_norm)} (current: '{meta.container}')."))

    return outcomes
