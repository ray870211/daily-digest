"""Audio transcription using faster-whisper."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


def _log(msg: str):
    print(f"    [transcriber] {msg}", file=sys.stderr)


def transcribe_video(video_url: str) -> str:
    """Download audio from a video URL and transcribe with faster-whisper."""
    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = Path(tmpdir) / "audio.m4a"

        # Download audio only
        cmd = [
            "yt-dlp",
            "-f", "bestaudio[ext=m4a]/bestaudio",
            "--no-playlist",
            "-o", str(audio_path),
            video_url,
        ]
        _log(f"Downloading audio: {video_url}")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            _log(f"Audio download error: {e}")
            return ""

        if result.returncode != 0:
            _log(f"Audio download failed: {result.stderr[:500]}")
            return ""

        # Find the actual downloaded file (extension might differ)
        audio_files = list(Path(tmpdir).glob("audio.*"))
        if not audio_files:
            _log("No audio file found after download")
            return ""

        actual_audio = audio_files[0]
        _log(f"Audio file: {actual_audio.name} ({actual_audio.stat().st_size // 1024} KB)")

        return transcribe_audio(str(actual_audio))


def transcribe_audio(audio_path: str) -> str:
    """Transcribe an audio file using faster-whisper."""
    _log("Loading whisper model (tiny)...")
    from faster_whisper import WhisperModel

    model = WhisperModel("tiny", device="cpu", compute_type="int8")

    _log("Transcribing...")
    segments, info = model.transcribe(audio_path, language="zh")
    _log(f"Detected language: {info.language} (prob={info.language_probability:.2f})")

    lines = []
    count = 0
    for segment in segments:
        lines.append(segment.text.strip())
        count += 1
        if count % 100 == 0:
            _log(f"  ...{count} segments ({int(segment.end)}s)")

    text = "\n".join(lines)
    _log(f"Transcription done: {len(text)} chars, {len(lines)} segments")
    return text
