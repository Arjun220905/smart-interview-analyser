"""
audio_extraction.py

Extracts a WAV audio track from a video file (WebM or MP4) for Whisper.

Root cause of the MoviePy "failed to read duration" error
─────────────────────────────────────────────────────────
Browser MediaRecorder writes a live WebM stream.  The Matroska container
spec stores the total duration in the SeekHead/Cues section, which is only
written *after* the stream ends.  When the browser closes the stream
normally the duration is present; when the tab is closed mid-recording, or
when the blob is assembled from chunks, the duration field is often missing
or zero.  MoviePy 1.0.3 calls `ffmpeg -i <file>` to probe duration and
raises if it cannot parse the value.

Fix: remux the raw WebM through ffmpeg into a clean WebM before handing it
to MoviePy.  The remux pass (`-c copy`) is near-instant (no re-encoding)
and forces ffmpeg to rewrite the container headers with a correct duration.
"""

import os
import logging
import subprocess
import imageio_ffmpeg
import moviepy.config as mpy_cfg
from moviepy.editor import VideoFileClip

log = logging.getLogger(__name__)

# ── Point MoviePy at the bundled ffmpeg binary ────────────────────────────
# imageio_ffmpeg ships a static ffmpeg build so we never depend on a system
# PATH entry.  Set it once at import time so every MoviePy call uses it.
_FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
mpy_cfg.FFMPEG_BINARY = _FFMPEG
log.info("[audio] ffmpeg binary: %s", _FFMPEG)


def _remux_webm(src: str, dst: str) -> None:
    """
    Remux *src* into *dst* using ffmpeg stream-copy.

    This rewrites the Matroska container headers (including the duration
    field) without re-encoding any audio or video data.  The operation
    takes < 1 second even for long recordings.
    """
    cmd = [
        _FFMPEG,
        "-y",           # overwrite output without asking
        "-i", src,      # input file
        "-c", "copy",   # stream-copy: no re-encoding
        dst,            # output file
    ]
    log.info("[audio] remuxing: %s", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        log.error("[audio] ffmpeg remux stderr:\n%s", result.stderr)
        raise RuntimeError(
            f"ffmpeg remux failed (exit {result.returncode}).\n"
            f"stderr: {result.stderr[-500:]}"
        )
    log.info("[audio] remux complete → %s", dst)


def extract_audio(video_path: str, output_path: str = "output/audio.wav") -> None:
    """
    Extract audio from *video_path* and write a WAV file to *output_path*.

    Steps
    ─────
    1. Validate the input file exists and is non-empty.
    2. Remux the video through ffmpeg to fix any missing duration header.
    3. Open the remuxed file with MoviePy and write the WAV.
    4. Clean up the temporary remuxed file.
    """
    # ── 1. Validate input ─────────────────────────────────────────────────
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path!r}")

    size = os.path.getsize(video_path)
    log.info("[audio] input file: %s  size: %d bytes", video_path, size)

    if size == 0:
        raise ValueError(f"Video file is empty (0 bytes): {video_path!r}")

    if size < 1024:
        log.warning("[audio] file is very small (%d bytes) — may be corrupt", size)

    # ── 2. Ensure output directory exists ─────────────────────────────────
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # ── 3. Remux to fix container headers ─────────────────────────────────
    # Place the remuxed file alongside the original with a _remuxed suffix.
    base, ext = os.path.splitext(video_path)
    remuxed_path = f"{base}_remuxed{ext or '.webm'}"

    try:
        _remux_webm(video_path, remuxed_path)
    except RuntimeError as exc:
        # If remux fails (e.g. truly corrupt file) fall back to the original
        # and let MoviePy try — it may still work for MP4 uploads.
        log.warning("[audio] remux failed, falling back to original: %s", exc)
        remuxed_path = video_path

    # ── 4. Extract audio with MoviePy ─────────────────────────────────────
    log.info("[audio] opening with MoviePy: %s", remuxed_path)
    try:
        with VideoFileClip(remuxed_path) as clip:
            if clip.audio is None:
                raise ValueError(
                    f"No audio track found in {remuxed_path!r}. "
                    "Make sure the browser records with audio enabled."
                )
            duration = clip.duration
            log.info("[audio] clip duration: %.2f s", duration or 0)
            clip.audio.write_audiofile(
                output_path,
                logger=None,   # suppress MoviePy's own progress bar
            )
    except Exception:
        log.exception("[audio] MoviePy failed on %s", remuxed_path)
        raise

    log.info("[audio] WAV written: %s", output_path)

    # ── 5. Clean up remuxed temp file ─────────────────────────────────────
    if remuxed_path != video_path and os.path.exists(remuxed_path):
        try:
            os.remove(remuxed_path)
        except OSError as exc:
            log.warning("[audio] could not remove temp file %s: %s", remuxed_path, exc)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    extract_audio("sample.webm")
